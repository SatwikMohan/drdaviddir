"""Discoverable inventory of existing, application-approved capabilities."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Capability:
    name: str
    description: str
    input_schema: dict
    output_schema: dict
    permissions: tuple[str, ...]
    timeout_seconds: float
    risk: str
    approval_required: bool
    available: bool = True


CAPABILITIES = {
    "local_retrieval": Capability("local_retrieval", "Search the indexed local knowledge base",
        {"question": "str"}, {"evidence": "str"}, ("read_index",), 30, "low", False),
    "user_memory": Capability("user_memory", "Retrieve relevant user-provided context",
        {"question": "str", "user_id": "str"}, {"context": "str"}, ("read_memory",), 30, "low", False),
    "visual_perception": Capability("visual_perception", "Analyse an explicitly enabled camera frame locally",
        {"frame": "jpeg"}, {"observation": "dict"}, ("camera_consent",), 180, "moderate", True),
    "voice_response": Capability("voice_response", "Speak through the existing Echo voice pipeline",
        {"text": "str"}, {"audio": "wav"}, ("user_interaction",), 45, "moderate", False),
}


def discover(permission_set=()):
    permissions = set(permission_set)
    return tuple(cap for cap in CAPABILITIES.values()
                 if cap.available and set(cap.permissions).issubset(permissions))
