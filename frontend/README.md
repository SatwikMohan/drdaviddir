# Voice interface

Served by `backend/main.py`; no separate frontend server or build step.
`voice/interaction.js` owns capture, VAD, interruption and audio playback.
`avatar_renderer.py` packages `assets/David_Penman_Web.glb`, the local Three.js modules and Meshopt decoder. The ARKit face targets drive blinking, subtle expressions and audio reactive jaw and mouth shapes.
See the root README for startup and browser acceptance tests.
