"""
基于飞书官方 lark-oapi WebSocket 示例的机器人运行器。

要求：通过环境变量提供凭证，SDK 会从环境变量读取：
- LARK_APP_ID / LARK_APP_SECRET（或 SDK 兼容的变量）

逻辑：完全沿用官方示例（收到消息即回声回复）。
本运行器仅负责在应用启动时启动长连接，在应用关闭时优雅停止。
"""

import os
import threading
import logging
import lark_oapi as lark
from lark_oapi.api.im.v1 import (
    P2ImMessageReceiveV1,
    CreateMessageRequest,
    CreateMessageRequestBody,
    ReplyMessageRequest,
    ReplyMessageRequestBody,
    ReplyMessageResponse,
)
from app.services.detection_common import run_full_detection, format_status_message


logger = logging.getLogger(__name__)


class FeishuWSBot:
    """封装飞书官方 WebSocket 机器人的启动/停止生命周期，并支持 status 查询。"""

    def __init__(self, network_detector=None) -> None:
        # 是否启用通过环境变量控制，默认不启用，避免无配置时报错
        self.enabled = os.getenv("FEISHU_WS_ENABLED", "false").lower() == "true"
        self.network_detector = network_detector
        # 可选授权：仅允许特定 open_id（与回调版保持一致变量名）
        self.authorized_user_id = os.getenv('FEISHU_AUTHORIZED_USER_ID')

        # 线程/状态
        self._thread: threading.Thread | None = None
        self._running: bool = False

        # SDK客户端占位（在 start 内部创建，避免在未启用时初始化）
        self._client = None
        self._ws_client = None

    def _build_event_handler(self, client: lark.Client):
        # 事件处理逻辑完全复用官方示例
        def do_p2_im_message_receive_v1(data: P2ImMessageReceiveV1) -> None:
            import json

            # 提取文本
            text = ""
            if data.event.message.message_type == "text":
                try:
                    text = (json.loads(data.event.message.content).get("text") or "").strip()
                except Exception:
                    text = ""

            # 授权校验（如配置）
            if self.authorized_user_id:
                sender = data.event.get('sender') or {}
                user_identity = sender.get('sender_id', {}).get('open_id') or sender.get('sender_id', {}).get('user_id')
                if user_identity != self.authorized_user_id:
                    # 改为直接按 chat_id 发送新消息（不回复某条消息）
                    unauthorized_req = (
                        CreateMessageRequest.builder()
                        .receive_id_type("chat_id")
                        .request_body(
                            CreateMessageRequestBody.builder()
                            .receive_id(data.event.message.chat_id)
                            .msg_type("text")
                            .content(json.dumps({"text": "❌ 未授权访问"}, ensure_ascii=False))
                            .build()
                        )
                        .build()
                    )
                    client.im.v1.message.create(unauthorized_req)
                    return

            # status 或 /status：执行网络检测（严格匹配，仅允许纯指令）
            import re
            lowered = (text or "").strip().lower()
            if re.fullmatch(r"/?status", lowered):
                # 先回一条加载提示（快速返回以便 ACK）
                loading_create = (
                    CreateMessageRequest.builder()
                    .receive_id_type("chat_id")
                    .request_body(
                        CreateMessageRequestBody.builder()
                        .receive_id(data.event.message.chat_id)
                        .msg_type("text")
                        .content(json.dumps({"text": "🔍 正在检测网络状态，请稍候..."}, ensure_ascii=False))
                        .build()
                    )
                    .build()
                )
                try:
                    client.im.v1.message.create(loading_create)
                except Exception:
                    pass

                # 在后台线程中执行检测并发送结果，避免阻塞回调
                def _run_status_detection_async(chat_id: str) -> None:
                    try:
                        result_dict = run_full_detection(self.network_detector)
                        reply_text = format_status_message(result_dict)
                    except Exception as e:
                        reply_text = f"❌ 检测失败: {e}"

                    resp_create = (
                        CreateMessageRequest.builder()
                        .receive_id_type("chat_id")
                        .request_body(
                            CreateMessageRequestBody.builder()
                            .receive_id(chat_id)
                            .msg_type("text")
                            .content(json.dumps({"text": reply_text}, ensure_ascii=False))
                            .build()
                        )
                        .build()
                    )
                    try:
                        client.im.v1.message.create(resp_create)
                    except Exception:
                        pass

                threading.Thread(
                    target=_run_status_detection_async,
                    args=(data.event.message.chat_id,),
                    name="feishu-status-detection",
                    daemon=True,
                ).start()
                return

            # 其他文本：保持官方示例的回声行为
            res_content = text if text else "解析消息失败，请发送文本消息\nparse message failed, please send text message"
            content = json.dumps({"text": "收到你发送的消息：" + res_content + "\nReceived message:" + res_content})

            # 统一改为直接按 chat_id 发送新消息（不使用 reply 接口）
            request = (
                CreateMessageRequest.builder()
                .receive_id_type("chat_id")
                .request_body(
                    CreateMessageRequestBody.builder()
                    .receive_id(data.event.message.chat_id)
                    .msg_type("text")
                    .content(content)
                    .build()
                )
                .build()
            )
            response = client.im.v1.message.create(request)
            if not response.success():
                raise Exception(
                    f"client.im.v1.message.create failed, code: {response.code}, msg: {response.msg}, log_id: {response.get_log_id()}"
                )

        event_handler = (
            lark.EventDispatcherHandler.builder("", "")
            .register_p2_im_message_receive_v1(do_p2_im_message_receive_v1)
            .build()
        )
        return event_handler

    # 公用格式化已迁移到 detection_common

        event_handler = (
            lark.EventDispatcherHandler.builder("", "")
            .register_p2_im_message_receive_v1(do_p2_im_message_receive_v1)
            .build()
        )
        return event_handler

    def _run(self) -> None:
        try:
            # 读取 APP_ID/SECRET（优先环境变量，其次 SDK 已有配置）
            app_id = os.getenv("LARK_APP_ID") or getattr(lark, "APP_ID", None)
            app_secret = os.getenv("LARK_APP_SECRET") or getattr(lark, "APP_SECRET", None)
            self._client = lark.Client.builder().app_id(app_id).app_secret(app_secret).build()
            event_handler = self._build_event_handler(self._client)

            # 根据环境变量控制 SDK 的日志级别，默认 INFO，可设置为 DEBUG/INFO/WARNING/ERROR
            level_str = (os.getenv("FEISHU_WS_LOG_LEVEL") or "INFO").upper()
            level_map = {
                "DEBUG": lark.LogLevel.DEBUG,
                "INFO": lark.LogLevel.INFO,
                "WARNING": lark.LogLevel.WARNING,
                "ERROR": lark.LogLevel.ERROR,
            }
            ws_log_level = level_map.get(level_str, lark.LogLevel.DEBUG)

            self._ws_client = lark.ws.Client(
                app_id,
                app_secret,
                event_handler=event_handler,
                log_level=lark.LogLevel.DEBUG,
            )

            logger.info("启动飞书 WS 机器人长连接...")
            self._ws_client.start()
        except Exception as e:
            logger.error("飞书 WS 机器人运行异常: %s", e, exc_info=True)
        finally:
            self._running = False

    def start(self) -> bool:
        """启动 WS 机器人（后台线程）。"""
        logger.info("Feishu WS Bot 启动检查: enabled=%s", self.enabled)
        if not self.enabled:
            logger.info("Feishu WS Bot 未启用（FEISHU_WS_ENABLED != true）")
            return False
        if self._running:
            logger.warning("Feishu WS Bot 已在运行")
            return True

        # 基础配置存在性提示（优先从环境变量读取，避免 SDK 在导入时未加载 .env 导致为空）
        app_id = os.getenv("LARK_APP_ID") or getattr(lark, "APP_ID", None)
        app_secret = os.getenv("LARK_APP_SECRET") or getattr(lark, "APP_SECRET", None)
        masked_app_id = (app_id[-4:] if isinstance(app_id, str) and len(app_id) >= 4 else "")
        logger.info("Feishu WS Bot 配置检查: has_app_id=%s(hashed:****%s), has_app_secret=%s",
                    bool(app_id), masked_app_id, bool(app_secret))
        if not (app_id and app_secret):
            logger.error("缺少飞书凭证：请设置 LARK_APP_ID / LARK_APP_SECRET 环境变量")
            return False

        self._running = True
        self._thread = threading.Thread(target=self._run, name="feishu-ws-bot", daemon=True)
        self._thread.start()
        logger.info("Feishu WS Bot 后台线程已启动: thread_alive=%s", self._thread.is_alive())
        return True

    def stop(self) -> bool:
        """停止 WS 机器人。SDK 没有显式 stop，这里尽量优雅结束。"""
        if not self._running:
            logger.info("Feishu WS Bot 未在运行")
            return True

        try:
            logger.info("正在停止飞书 WS 机器人...")
            # lark.ws.Client 未暴露显式关闭方法，依赖进程结束。
            # 若后续 SDK 支持关闭，这里可调用 self._ws_client.stop() 等方法。
            # 为尽量优雅，等待后台线程短暂退出；无法主动断开时，在应用整体关闭时随进程退出。
            if self._thread and self._thread.is_alive():
                self._thread.join(timeout=5)
                logger.info("Feishu WS Bot 线程状态: alive=%s", self._thread.is_alive())
            return True
        except Exception as e:
            logger.error("停止飞书 WS 机器人异常: %s", e, exc_info=True)
            return False

    def is_running(self) -> bool:
        return self._running and self._thread is not None and self._thread.is_alive()


