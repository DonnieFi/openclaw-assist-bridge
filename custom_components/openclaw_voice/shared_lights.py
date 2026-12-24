"""Opt-in device-scoped shared voice: ordinary HA lights only, no speaker grants."""
import json
import re

OPTION = "shared_voice_lights"
TOOL = "shared_light"
_DEVICE = re.compile(r"[a-f0-9]{32}")
_LIGHT = re.compile(r"light\.[a-z0-9_]+")


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate device")
        result[key] = value
    return result


def parse_light_policy(raw):
    """Empty disables; an explicit empty map enables guard but admits nothing."""
    if raw == "":
        return None
    if not isinstance(raw, str) or len(raw) > 8192:
        raise ValueError("invalid shared voice light policy")
    policy = json.loads(raw, object_pairs_hook=_unique)
    if not isinstance(policy, dict) or len(policy) > 32:
        raise ValueError("invalid shared voice light policy")
    for device, lights in policy.items():
        if not _DEVICE.fullmatch(device) or not isinstance(lights, list) or len(lights) > 32:
            raise ValueError("invalid device or light list")
        if any(not isinstance(light, str) or not _LIGHT.fullmatch(light) for light in lights):
            raise ValueError("invalid light target")
        if len(lights) != len(set(lights)):
            raise ValueError("duplicate light target")
    return policy


class SharedLights:
    def __init__(self, allowed, is_exposed, execute):
        self.allowed = frozenset(allowed)
        self.is_exposed = is_exposed
        self.execute = execute

    def bundle(self):
        """Never include the native HA context or non-approved entity names."""
        lights = sorted(light for light in self.allowed if self.is_exposed(light))
        tool = {"name": TOOL, "description": "Turn one explicitly permitted light on or off.",
                "parameters": {"type": "object", "properties": {
                    "entity_id": {"type": "string", "enum": lights},
                    "action": {"type": "string", "enum": ["on", "off"]},
                }, "required": ["entity_id", "action"], "additionalProperties": False}}
        return {"prompt": "Shared voice lane. Only explicitly listed lights can be controlled. "
                "Do not use other tools or claim an action without a successful result.",
                "tools": [tool] if lights else []}

    async def call(self, name, args):
        if (name != TOOL or not isinstance(args, dict) or set(args) != {"entity_id", "action"}
                or not isinstance(args["entity_id"], str) or args["entity_id"] not in self.allowed
                or args["action"] not in ("on", "off") or not self.is_exposed(args["entity_id"])):
            return {"error": "Shared voice permits only approved lights and on/off."}, True
        if not await self.execute(args["entity_id"], args["action"]):
            return {"error": "Home Assistant could not confirm the light command. Do not retry automatically."}, True
        return {"accepted": True}, False


def for_input(entry, hass, user_input):
    raw = entry.options.get(OPTION, "")
    policy = parse_light_policy(raw)
    if policy is None:
        return None
    # Import lazily so unguarded installations keep their existing setup path.
    from homeassistant.components.homeassistant.exposed_entities import async_should_expose
    from homeassistant.helpers import entity_registry
    from homeassistant.exceptions import HomeAssistantError

    device_id = getattr(user_input, "device_id", None)
    # A browser user cannot request device authority on this dedicated shared lane.
    context = getattr(user_input, "context", None)
    allowed = policy.get(device_id, ()) if isinstance(device_id, str) and context is not None and not getattr(context, "user_id", None) else ()

    def exposed(light):
        state = hass.states.get(light)
        registered = entity_registry.async_get(hass).async_get(light)
        return (state is not None and state.state not in ("unknown", "unavailable")
                and registered is not None and registered.platform not in ("group", "template", "switch_as_x")
                and "entity_id" not in state.attributes
                and async_should_expose(hass, "conversation", light))

    async def execute(light, action):
        try:
            await hass.services.async_call("light", "turn_" + action, {"entity_id": light},
                                           blocking=True, context=context)
        except HomeAssistantError:
            return False
        return True

    return SharedLights(allowed, exposed, execute)
