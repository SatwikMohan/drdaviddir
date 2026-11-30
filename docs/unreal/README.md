# Unreal Engine avatar: local end-to-end setup

This guide uses one Windows machine for Unreal Engine, the FastAPI backend, and the browser. Unreal Pixel Streaming supplies the video viewport. A separate WebSocket carries facial morph weights from the voice page, through FastAPI, to the Unreal character. The spoken audio plays in the voice page; do not also play it in Unreal or it will echo. This receiver covers the seven morph targets currently sent by `frontend/unreal_renderer.py`. The broader 3.js head and eye animation has not been ported.

## 1. Prepare the character

1. Start with a **skeletal mesh FBX**, exported with skinning and facial blend shapes. A static mesh or a texture-only FBX cannot use this receiver. The source GLB used by the web renderer is not the Unreal test file.
2. Include these exact blend-shape names: `jawOpen`, `mouthFunnel`, `mouthSmileLeft`, `mouthSmileRight`, `eyeBlinkLeft`, `eyeBlinkRight`, `browInnerUp`. If your exporter prefixes names, either rename them in the source file or update the mapping in `PenmanFaceReceiver.cpp`.
3. In Unreal Editor, import the FBX as a **Skeletal Mesh** with **Import Morph Targets** enabled. Open the Skeletal Mesh and use the Morph Target Previewer to move `jawOpen` and a blink from 0 to 1. Fix the asset before continuing if these do not deform the face.
4. Put the character in a level and frame its head and chest with a fixed camera. Place an instance of `APenmanFaceReceiver` in the same level and assign the character's **Skeletal Mesh Component** to its `Face Mesh` property. The receiver must point to the live component in the level, not the asset in the Content Browser.

## 2. Add the receiver to the Unreal project

1. If the project is Blueprint-only, use **Tools > New C++ Class** to create an Actor. This creates a C++ source module and build files. Close Unreal Editor after the project has generated them.
2. Copy [PenmanFaceReceiver.h](PenmanFaceReceiver.h) and [PenmanFaceReceiver.cpp](PenmanFaceReceiver.cpp) into `<YourProject>/Source/<YourProject>/`. These are example source files; they are not compiled by this Python repository.
3. In `<YourProject>/Source/<YourProject>/<YourProject>.Build.cs`, add `"WebSockets"` and `"Json"` to `PublicDependencyModuleNames` or `PrivateDependencyModuleNames`. Keep the dependencies already in that file. The resulting list should include `Core`, `CoreUObject`, `Engine`, `InputCore`, `WebSockets`, and `Json`.
4. Regenerate project files if prompted, build the project in Visual Studio or via Unreal Editor, and reopen the level. If Unreal and FastAPI run on the same machine, leave the Actor's `Backend Socket Url` as `ws://127.0.0.1:8000/avatar-control?role=unreal`. If they run on separate machines, use the backend machine's reachable LAN address and allow port 8000; also configure the FastAPI host and browser origin for that deployment.

The receiver connects during `BeginPlay`, retries every two seconds if disconnected, parses `type: "face"` messages, and applies each numeric `morphs` entry with `SetMorphTarget` on the game thread. It does not need to send messages back.

## 3. Set up Pixel Streaming

1. In Unreal Editor, enable **Pixel Streaming** or **Pixel Streaming 2** under **Edit > Plugins** and restart. Use **Standalone Game** or a packaged build; normal Play In Editor viewport mode is not the Pixel Streaming test path.
2. Get the [Pixel Streaming Infrastructure](https://github.com/EpicGamesExt/PixelStreamingInfrastructure) branch matching your Unreal Engine version. Epic also documents the `get_ps_servers.bat` helper in the engine's Pixel Streaming `Resources/WebServers` folder.
3. On Windows, run `SignallingWebServer\platform_scripts\cmd\setup.bat` once from that infrastructure checkout, then run `SignallingWebServer\platform_scripts\cmd\start_with_stun.bat`. Its default local endpoints are player HTTP port **80** and Unreal streamer WebSocket port **8888**. If port 80 is occupied, change the signalling server port and use the resulting player URL in the backend config.
4. Launch the packaged Unreal application with `-PixelStreamingURL=ws://127.0.0.1:8888` appended to its command line. For Standalone Game, put the same argument in **Editor Preferences > Level Editor > Play > Additional Launch Parameters**.
5. Open `http://127.0.0.1/` directly. Confirm that the signalling server reports a streamer connection and that the character is visible before using the voice page. The player may require a click to start its stream.

## 4. Start this backend in Unreal mode

1. Set `USE_3_JS = False` in `backend/config.py`. Set `UNREAL_PIXEL_STREAMING_URL` to the working player URL from step 3, normally `http://127.0.0.1:80/`. Restart FastAPI after changing Python config.
2. Provide the normal application prerequisites: `OPENAI_API_KEY`, dependencies in `backend/requirements.txt`, and the existing indexed data used by the voice app. Follow the [root startup guide](../../README.md) if these are not set up yet.
3. From the repository root in PowerShell, run `.\.venv\Scripts\python.exe backend/main.py`. Open `http://127.0.0.1:8000/` in the browser. The Unreal player should appear behind the voice controls. Click the player if it requests a start gesture.
4. Click the microphone, ask a question, and wait for the spoken reply. The mouth should move while the browser plays speech. During listening, the mouth smile and inner brow change slightly; the character also blinks periodically.

## 5. Verify each connection

| Check | Expected result | If it fails |
| --- | --- | --- |
| `http://127.0.0.1/` | Unreal character video | Check the signalling server, Unreal launch argument, and GPU support. |
| `http://127.0.0.1:8000/` | Voice UI with the streamed character | Check `USE_3_JS`, `UNREAL_PIXEL_STREAMING_URL`, and restart the backend. |
| Browser DevTools > Network > WS | `/avatar-control?role=browser` connected and sending `face` JSON about 20 times/s | Check browser console, backend port, and that the page is served from the backend origin. |
| Unreal receiver Actor | `Backend Socket Url` points to backend; `Face Mesh` references the character component | Check Actor placement, URL, and backend availability. |
| Skeletal Mesh Previewer | Each required morph deforms the face | Reimport the FBX with morph targets and check exact names. |

`/ready` checks the voice service prerequisites. It does **not** test the Pixel Streaming server or the Unreal receiver. An iframe load only means the player page loaded; use the direct player and WebSocket checks above to confirm video and facial control.

## References

- [Epic: Getting Started with Pixel Streaming](https://dev.epicgames.com/documentation/en-us/unreal-engine/getting-started-with-pixel-streaming-in-unreal-engine)
- [Epic: Pixel Streaming Infrastructure and engine version matching](https://dev.epicgames.com/documentation/en-us/unreal-engine/pixel-streaming-infrastructure)
- [Epic: FBX Skeletal Mesh Pipeline](https://dev.epicgames.com/documentation/unreal-engine/fbx-skeletal-mesh-pipeline-in-unreal-engine)
- [Epic: Morph Target Previewer and Set Morph Target](https://dev.epicgames.com/documentation/unreal-engine/morph-target-previewer)
- [Epic: IWebSocket API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/WebSockets/IWebSocket)
