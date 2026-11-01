# Main

Migrated from the legacy Node layout. Review the orchestration notes below before running.

- classify_intent: 判断本轮输入是新增行程、追问细节还是修改行程，并生成补问清单。
- collect_info: 按目的地与日期采集天气、活动、交通、住宿，登记来源。
- generate_itinerary: 把素材编排成逐日行程，含预算分项与备选方案。
- parse_requirements: 从用户描述中抽取目的地、天数、人数、预算与偏好，结构化输出。
- review: 对行程内容做事实与自洽校验，输出通过或驳回。
