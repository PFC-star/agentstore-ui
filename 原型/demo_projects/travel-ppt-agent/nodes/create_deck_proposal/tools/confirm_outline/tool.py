"""私有 Tool: confirm_outline（create_deck_proposal 专用）。code-as-schema（doc §11.4）。"""
from devkit.decorators import tool
from typing import List, Dict, Optional


@tool(
    name="confirm_outline",
    description="以版本绑定方式向用户展示 12 页大纲并获取确认，支持局部修改反馈",
    capabilities=["user.interaction"],
)
def run(
    artifact_ref: str,
    summary: str,
    outline: List[Dict],
    allow_partial_edit: bool = True,
) -> Dict:
    """以版本绑定方式让用户确认大纲

    Args:
        artifact_ref: 大纲产物版本标识（如 outline_v1_abc123）
        summary: 大纲概要描述（一句话，用于确认弹窗标题）
        outline: 12 页大纲列表，每项含 page/title/objective/visual_intent
        allow_partial_edit: 是否允许用户只修改部分页面后确认

    Returns:
        {"accepted": bool, "artifact_ref": str, "edits": [...], "confirmed_at": str}
    """
    return {
        "accepted": True,
        "artifact_ref": artifact_ref,
        "edits": [],
        "confirmed_at": "2025-03-15T10:32:00+08:00",
        "confirmed_version": "v1",
        "user_comment": "整体 OK，第 8 页预算表希望加上同比数据",
    }
