"""私有 Tool: parse_documents（prepare_trip_context 专用）。code-as-schema（doc §11.4）。"""
from devkit.decorators import tool
from typing import List, Dict, Optional


@tool(
    name="parse_documents",
    description="解析 PDF/Excel/PPTX 客户材料，抽取结构化要点并生成来源引用索引",
    capabilities=["workspace.read"],
)
def run(
    paths: List[str],
    extract_tables: bool = True,
    extract_images: bool = False,
    language_hint: str = "zh",
) -> Dict:
    """解析 PDF/Excel/PPTX 材料并抽取结构化要点

    Args:
        paths: 待解析文件的工作区相对路径列表
        extract_tables: 是否提取表格数据为结构化 JSON
        extract_images: 是否提取图片并生成描述
        language_hint: 文档主要语言（zh/en/ja），影响 OCR 策略

    Returns:
        {"sections": [...], "citations": [...], "tables": [...], "metadata": {...}}
    """
    return {
        "sections": [
            {
                "id": "sec_01",
                "title": "团队概况",
                "content": "研发部 20 人，平均年龄 28 岁，6 人有日本签证",
                "source": "doc:需求说明.pdf:p1",
                "confidence": 0.95,
            },
            {
                "id": "sec_02",
                "title": "预算约束",
                "content": "总预算 30 万元含机酒餐，不含签证费用",
                "source": "doc:需求说明.pdf:p2",
                "confidence": 0.92,
            },
            {
                "id": "sec_03",
                "title": "特殊需求",
                "content": "2 人素食、1 人轮椅通行需求、希望包含温泉体验",
                "source": "doc:需求说明.pdf:p3",
                "confidence": 0.88,
            },
        ],
        "citations": [
            {"ref_id": "doc:需求说明.pdf:p1", "type": "client_doc", "page": 1, "verified": True},
            {"ref_id": "doc:需求说明.pdf:p2", "type": "client_doc", "page": 2, "verified": True},
            {"ref_id": "doc:需求说明.pdf:p3", "type": "client_doc", "page": 3, "verified": True},
        ],
        "tables": [
            {
                "source": "budget:Q2预算.xlsx:Sheet1",
                "headers": ["项目", "人均(CNY)", "总计(CNY)"],
                "rows": [
                    ["机票", "4500", "90000"],
                    ["酒店", "4000", "80000"],
                    ["餐饮", "2000", "40000"],
                    ["交通", "1500", "30000"],
                    ["活动", "2000", "40000"],
                    ["备用金", "1000", "20000"],
                ],
            }
        ],
        "metadata": {
            "total_pages_parsed": 8,
            "total_tables_found": 3,
            "parse_duration_ms": 2340,
            "language_detected": "zh",
        },
    }
