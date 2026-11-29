# Voice interface

Served by `backend/main.py`; no separate frontend server or build step.
`voice/interaction.js` owns capture, VAD, interruption and audio playback.
`avatar_renderer.py` packages `assets/David_Penman_Web.glb`, the local Three.js modules and Meshopt decoder. The ARKit face targets drive audio reactive mouth shapes, eye contact, glances, blinks, brows and small head movements during each conversation state.

The default voice path sends the answer directly without a separately synthesized acknowledgement. Set `ACKNOWLEDGEMENT_ENABLED=1` or `PROGRESS_UPDATES_ENABLED=1` to restore those spoken cues. Shorter voice activity detection and an earlier first speech segment reduce the wait before the answer begins.

The microphone is the only visible control. Once pressed, it requests microphone and camera permission and enables nearby speech awareness. Camera failure does not prevent voice conversation. Nearby speech detected while the agent is idle is transcribed through the configured STT service and stored as unattributed speech in `backend/conversation_log.sqlite3`; the log also stores user turns and agent replies. Raw ambient audio is discarded after transcription. A small recent excerpt can inform a subsequent user turn. Browser media permissions still govern capture, and closing the page stops the tracks.

The camera frames the head and upper chest. Speech is phrased for a small group. When the microphone flags a recording as uncertain, the character asks aloud for the question to be repeated instead of answering a guessed transcription. A close or directional microphone will still help in a noisy room.
See the root README for startup and browser acceptance tests.
