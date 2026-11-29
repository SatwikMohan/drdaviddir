"""Conservative, session-local permission policy for unsolicited speech."""
from dataclasses import dataclass, field
import time


SHARED = {"GROUP_CONVERSATION", "AUDIENCE_OR_LECTURE", "PRESENTATION", "MEETING", "PUBLIC_ENVIRONMENT"}
PRIVATE = {"PRIVATE_SOLO", "PRIVATE_ONE_TO_ONE"}


@dataclass
class AgentState:
    topic: str = ""
    pending_follow_up: str = ""
    user_occupied: bool = False
    silence_requested: bool = False
    autonomous_speech_allowed: bool = False
    last_meaningful_interaction: float = 0.0
    last_spontaneous_interaction: float = 0.0
    visual_sequence: int = 0


@dataclass(frozen=True)
class Decision:
    decision: str
    reason: str
    confidence: float = 0.0
    interruption_risk: float = 1.0
    relevant_context: tuple = field(default_factory=tuple)
    proposed_action: str | None = None
    expires_at: float | None = None


def decide(state, visual=None, audio=None, *, client_state="idle", busy=False,
           camera_enabled=False, now=None, min_confidence=.8, max_risk=.2,
           cooldown=120, context_ttl=45):
    """No timer or scene change alone is a reason to speak."""
    now = time.monotonic() if now is None else now
    if client_state != "idle" or busy:
        return Decision("WAIT", "User interaction has priority")
    if state.silence_requested or not state.autonomous_speech_allowed:
        return Decision("SUPPRESS", "Autonomous speech is not permitted")
    if not audio or now - audio.get("received_at", 0) > min(context_ttl, 2):
        return Decision("OBSERVE", "No recent local audio awareness")
    if audio.get("speech_activity"):
        return Decision("SUPPRESS", "Nearby speech is active")
    if not camera_enabled or not visual:
        return Decision("OBSERVE", "No current visual context")
    if now - visual.get("received_at", 0) > context_ttl:
        return Decision("OBSERVE", "Visual context expired")
    social = visual.get("social_context") or {}
    environment = social.get("environment_type", "UNKNOWN")
    confidence = min(float(visual.get("confidence", 0)), float(social.get("confidence", 0)))
    risk = float(social.get("interruption_risk", 1))
    if environment in SHARED or environment not in PRIVATE:
        return Decision("SUPPRESS", "Shared or uncertain environment", confidence, risk)
    if confidence < min_confidence or risk > max_risk:
        return Decision("OBSERVE", "Social context is uncertain", confidence, risk)
    if state.user_occupied:
        return Decision("WAIT", "User appears occupied", confidence, risk)
    if now - state.last_spontaneous_interaction < cooldown:
        return Decision("WAIT", "Recent spontaneous interaction", confidence, risk)
    if not state.pending_follow_up:
        return Decision("THINK", "No authorised conversational reason", confidence, risk)
    return Decision("SPEAK", "Authorised follow-up", confidence, risk,
                    (state.topic,), state.pending_follow_up, now + 10)


def still_permitted(decision, state, visual, audio=None, **kwargs):
    if decision.decision != "SPEAK" or (decision.expires_at and time.monotonic() > decision.expires_at):
        return False
    fresh = decide(state, visual, audio, **kwargs)
    return fresh.decision == "SPEAK" and fresh.proposed_action == decision.proposed_action
