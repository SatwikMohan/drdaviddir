# Voice interface

Served by `backend/main.py`; no separate frontend server or build step.
`voice/interaction.js` owns capture, VAD, interruption and audio playback.
`avatar_renderer.py` packages `assets/David_Penman_Web.glb`, the local Three.js modules and Meshopt decoder. The ARKit face targets drive audio reactive mouth shapes, eye contact, glances, blinks, brows and small head movements during each conversation state.

The default voice path sends the answer directly without a separately synthesized acknowledgement. Set `ACKNOWLEDGEMENT_ENABLED=1` or `PROGRESS_UPDATES_ENABLED=1` to restore those spoken cues. Shorter voice activity detection and an earlier first speech segment reduce the wait before the answer begins.

The camera frames the head and upper chest. Speech is phrased for a small group. Conversation history is retained internally for follow-up answers, with no visible transcript panel. When the microphone flags a recording as uncertain, the character asks aloud for the question to be repeated instead of answering a guessed transcription. A close or directional microphone will still help in a noisy room.
See the root README for startup and browser acceptance tests.
