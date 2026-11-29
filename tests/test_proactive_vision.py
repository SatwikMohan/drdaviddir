import time
from services.autonomy import AgentState, decide


def scene(environment="PRIVATE_SOLO"):
    return {"received_at": time.monotonic(), "confidence": .95,
            "social_context": {"environment_type": environment, "confidence": .95,
                               "interruption_risk": .1 if environment == "PRIVATE_SOLO" else .9}}


def quiet_audio():
    return {"received_at": time.monotonic(), "speech_activity": False}


def test_default_silence():
    assert decide(AgentState(), camera_enabled=False).decision != "SPEAK"


def test_scene_and_idle_do_not_authorise_speech():
    assert decide(AgentState(), scene(), camera_enabled=True).decision != "SPEAK"
    state = AgentState(autonomous_speech_allowed=True)
    assert decide(state, scene(), quiet_audio(), camera_enabled=True, now=time.monotonic() + 30).decision != "SPEAK"


def test_shared_scenes_and_speech_suppress_follow_up():
    state = AgentState(autonomous_speech_allowed=True, pending_follow_up="the research")
    for kind in ("GROUP_CONVERSATION", "AUDIENCE_OR_LECTURE", "PRESENTATION", "MEETING", "PUBLIC_ENVIRONMENT", "UNKNOWN"):
        assert decide(state, scene(kind), quiet_audio(), camera_enabled=True).decision != "SPEAK"
    assert decide(state, scene(), {"received_at": time.monotonic(), "speech_activity": True}, camera_enabled=True).decision != "SPEAK"
    assert decide(state, scene(), camera_enabled=True, client_state="listening").decision != "SPEAK"


def test_explicit_follow_up_and_silence_preference():
    state = AgentState(autonomous_speech_allowed=True, pending_follow_up="the research")
    assert decide(state, scene(), quiet_audio(), camera_enabled=True).decision == "SPEAK"
    state.silence_requested = True
    assert decide(state, scene(), camera_enabled=True).decision != "SPEAK"
