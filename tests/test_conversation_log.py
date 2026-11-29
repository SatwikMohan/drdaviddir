import asyncio
import base64
from unittest.mock import AsyncMock, patch

import config
from services import conversation_log
from services.conversation import Conversation


def test_log_retains_order_and_source(tmp_path):
    with patch.object(config, "CONVERSATION_LOG_DB_FILE", str(tmp_path / "conversation.sqlite3")):
        conversation_log.append("person-123", "user", "  Good morning  ", "turn-1")
        conversation_log.append("person-123", "assistant", "Good morning.", "turn-1")
        conversation_log.append("person-123", "ambient", "A nearby speaker is talking.")
        assert conversation_log.recent("person-123") == [
            ("user", "Good morning"), ("assistant", "Good morning."),
            ("ambient", "A nearby speaker is talking.")]
        assert conversation_log.recent("someone-else") == []


def test_ambient_transcription_is_logged_without_agent_reply(tmp_path):
    class Socket:
        async def send_json(self, event):
            raise AssertionError("Ambient speech must not trigger a reply")

    async def run():
        with patch.object(config, "CONVERSATION_LOG_DB_FILE", str(tmp_path / "conversation.sqlite3")), \
             patch("services.conversation.api.transcribe", AsyncMock(return_value="The lecture begins now.")):
            session = Conversation(Socket(), asyncio.Semaphore(1))
            session.submit_ambient({"user_id": "person-123", "audio": base64.b64encode(b"RIFF" + b"x" * 200).decode()})
            await asyncio.wait_for(session.ambient_queue.join(), 2)
            await session.close()
            assert conversation_log.recent("person-123") == [("ambient", "The lecture begins now.")]
    asyncio.run(run())


def test_visual_question_waits_for_frame_after_utterance(tmp_path):
    class Socket:
        session = None
        async def send_json(self, event):
            if event["type"] == "audio":
                self.session.acknowledge(event)

    async def answer(*args):
        yield "The scene is visible."

    async def run():
        socket = Socket()
        session = Conversation(socket, asyncio.Semaphore(1))
        socket.session = session
        session.vision.enabled = True
        session.vision.sequence = 4
        observation = {"scene_summary": "New scene", "sequence_id": 5, "confidence": .9}
        with patch.object(config, "CONVERSATION_LOG_DB_FILE", str(tmp_path / "conversation.sqlite3")), \
             patch("services.conversation.api.transcribe", AsyncMock(return_value="What is in the camera?")), \
             patch.object(session.vision, "wait_for_sequence", AsyncMock(return_value=observation)) as wait, \
             patch("services.conversation.api.generate", side_effect=answer), \
             patch("services.conversation.api.synthesize", AsyncMock(return_value=b"RIFF")):
            await session.start({"request_id": "visual-0001", "audio": base64.b64encode(b"audio").decode(),
                                 "mime": "audio/wav", "visual_frame_sent": True})
            await session.task
        wait.assert_awaited_once_with(5, config.VISION_QUESTION_WAIT_SECONDS)
        await session.close()
    asyncio.run(run())
