# 质量检查器期望 table-composer 固定输出这组列。
# 这里使用英文列名，是因为测试用例和 table-composer 的默认列顺序也使用英文。
REQUIRED_COLUMNS = [
    "Product",
    "Positioning",
    "Core features",
    "Pricing",
    "Differentiation",
    "Official URL",
]


def run(payload):
    """Validate generated report text and return a small machine-readable result."""
    table_text = payload.get("table_text", "")
    evidence_text = payload.get("evidence_text", "")

    # 简化版 demo 检查：确认必需列都出现，并用 URL 数量近似衡量证据覆盖。
    missing = [col for col in REQUIRED_COLUMNS if col not in table_text]
    evidence_count = evidence_text.count("http")
    return {
        "ok": not missing and evidence_count >= 3,
        "missing_columns": missing,
        "evidence_count": evidence_count,
    }
