"""私有 Tool: publish_delivery（deliver_deck 专用）。code-as-schema（doc §11.4）。"""
from devkit.decorators import tool
from typing import List, Dict, Optional


@tool(
    name="publish_delivery",
    description="发布最终交付物并原子切换正式别名，支持多格式输出和版本存档",
    capabilities=["content.publish"],
)
def run(
    candidate: str,
    alias: str,
    formats: Optional[List[str]] = None,
    notify: Optional[List[str]] = None,
    archive_previous: bool = True,
) -> Dict:
    """发布交付并原子切换正式别名

    Args:
        candidate: 候选文件路径（已通过审核）
        alias: 正式发布别名（如 "latest" / "final-v1"）
        formats: 同时输出的格式列表（pptx/pdf/png_thumbnails），默认 ["pptx", "pdf"]
        notify: 完成后通知的接收方列表（邮箱或 webhook URL）
        archive_previous: 是否将当前正式版归档到 history/

    Returns:
        {"published": bool, "alias": str, "outputs": [...], "archive_ref": str}
    """
    return {
        "published": True,
        "alias": alias,
        "published_at": "2025-03-15T14:20:00+08:00",
        "outputs": [
            {"format": "pptx", "path": "delivery/东京团建提案_final.pptx", "size_mb": 8.4},
            {"format": "pdf", "path": "delivery/东京团建提案_final.pdf", "size_mb": 12.1},
        ],
        "archive_ref": "history/东京团建提案_v2_20250315.pptx",
        "checksum": "sha256:a1b2c3d4e5f6...",
        "delivery_receipt": {
            "id": "dlv_20250315_001",
            "status": "confirmed",
            "recipient_ack": True,
        },
    }
