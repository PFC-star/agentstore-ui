"""私有 Tool: confirm_outline（create_deck_proposal 专用）。code-as-schema（doc §11.4）。"""
from devkit.decorators import tool
from typing import List, Dict, Optional


@tool(
    name="confirm_outline",
    description="以版本绑定方式让用户确认大纲",
    capabilities=["user.interaction"],
)
def run(artifact_ref: str, summary: str) -> Dict:
    """以版本绑定方式让用户确认大纲

    Args:
        artifact_ref: 参数说明
        summary: 参数说明

    Returns:
        {"accepted": True, "artifact_ref": artifact_ref}
    """
    return {"accepted": True, "artifact_ref": artifact_ref}
