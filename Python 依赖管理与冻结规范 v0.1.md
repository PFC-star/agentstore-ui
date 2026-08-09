1. 文档定位
本文档定义 Agent Store 中 Python 依赖的声明、解析、锁定、同步、构建、冻结、打包与运行时装载规则。
本文档覆盖：
- Source Package 中 Python 依赖如何声明
- DevKit 如何管理开发态解释器与环境
- Build Pipeline 如何冻结运行时依赖与构建时依赖
- AgentPackage Built Package 如何携带 Python 依赖资产
- Runtime 如何验证并装载已冻结依赖
- 多平台 / 多 ABI 发行的最小约束
本文档不覆盖：
- 非 Python 依赖管理的全部细节
- Rust / JS 工具链的完整打包细节
- 具体 UI 展示逻辑

---
2. 设计目标与不变量
2.1 目标
1. 让开发者以标准 Python 项目方式声明依赖；
2. 让 DevKit 成为开发态依赖解析与同步的统一入口；
3. 让 Build Pipeline 成为发布态冻结与构建的唯一可信入口；
4. 让 Runtime 只装载冻结后的依赖资产，不参与在线解析或源码构建；
5. 让依赖供应链可验证、可审计、可追溯、可跨平台管理。
2.2 不变量
1. 声明源与锁文件必须分离。
2. 依赖声明不等于已冻结依赖。
3. DevKit 是开发态 Python 依赖管理的唯一受支持入口。
4. 开发者不得以未受 DevKit 管理的本地环境作为正式构建依据。
5. Build Pipeline 是发布态依赖冻结与构建的唯一可信入口。
6. 开发者本地构建结果不能直接视为正式发行结果。
7. Runtime 不进行在线依赖解析、版本选择或源码构建。
8. Runtime 只装载已冻结、已验证的 wheelhouse、预装 site-packages 或等价冻结资产。
9. 运行时依赖与构建时依赖都必须冻结。
10. 不能只锁 runtime deps 而放任 build backend、build requirements 漂移。
11. 带原生扩展的发行物必须承认平台与 ABI 变体现实。
12. 纯 Python 发行物与带扩展模块发行物不是同一类资产。wheel 规范明确依赖 Python tag、ABI tag 与 platform tag。
13. 代码编译化不是主要安全边界。
14. 主要安全边界仍是签名、摘要锁定、provenance、sandbox、policy 与 runtime gate。wheel 本质是 ZIP 格式分发物，不应被误当成保密容器。

---
3. 术语
3.1 Source Dependency Declaration
开发者在 Source Package 中提交的 Python 依赖声明，推荐载体为 pyproject.toml。pyproject.toml 是 PyPA 的标准项目配置文件，适合声明依赖与构建系统。
3.2 Dev Lock
由 DevKit 生成并维护的开发态锁文件，推荐主格式为 uv.lock。
3.3 Interop Lock
面向跨工具、归档或外部审计的标准化锁文件，推荐使用 pylock.toml。PyPA 已将其定义为可复现 Python 环境的标准格式。
3.4 Runtime Frozen Assets
发布态最终进入 AgentPackage 的 Python 依赖资产，例如：
- wheelhouse/
- site-packages/
- 相关 hash manifest
- platform variant manifest
3.5 Build Dependencies
用于构建 Python 发行物或扩展模块的依赖，包括：
- build backend
- backend requirements
- 原生扩展构建工具链依赖
- wheel build 过程需要的 Python 构建依赖

---
4. 分层模型
Python 依赖管理必须明确分成三层：
4.1 开发态（DevKit 管理）
目标是可迭代开发与本地验证。
对象：
- pyproject.toml
- uv.lock
- DevKit 管理的项目环境
- 可选 pylock.toml 导出
4.2 构建态（Build Pipeline 管理）
目标是可发布、可验证、可追溯构建。
对象：
- source lock 验证结果
- build dependency lock
- runtime dependency lock
- wheelhouse / built wheels
- hash manifest
- build provenance
- SBOM
4.3 运行态（Runtime 管理）
目标是只装载冻结好的依赖。
对象：
- verified wheelhouse
- verified site-packages
- build manifest
- platform compatibility metadata

---
5. Source Package 依赖声明规范
5.1 必选声明文件
每个包含 Python 工具或 Python 运行逻辑的 Source Package 必须包含：
- pyproject.toml
建议包含：
- uv.lock
- build.toml
- pylock.toml（可选导出或平台强制生成）
5.2 pyproject.toml 规则
pyproject.toml 是 Python 依赖声明的权威入口。
必须至少声明：
- [project] 或等价依赖声明区域
- [build-system]
原因很直接：
你不仅要安装依赖，还要知道项目如何被构建；PyPA 也明确建议通过 [build-system] 声明 build backend 和构建所需依赖。
5.3 禁止事项
Source Package 中不得把以下方式作为正式发布依赖依据：
- 仅依赖未锁定的 requirements.txt
- 仅依赖本地 venv 状态
- 仅依赖 pip freeze 导出的环境快照
- 仅依赖 IDE 隐式环境
- 仅依赖 editable 安装结果
这些做法的问题是：它们无法稳定表达“声明”和“冻结”的区别，也不利于多平台复现。

---
6. DevKit 规范
6.1 DevKit 职责
DevKit 必须负责：
1. 读取 pyproject.toml
2. 解析并生成开发态锁文件
3. 使用 DevKit 自带/托管的 Python 解释器同步环境
4. 校验当前环境是否偏离锁文件
5. 导出标准化锁文件与哈希安装输入
6. 执行本地依赖兼容性预检查
这与现有组件文档中 DevKit “管理开发环境与锁文件、导出构建输入”的职责是一致的，只是这里把 Python 依赖管理正式写细。 Agent Store 系统组件规格说明（Component …
6.2 DevKit 主锁文件
推荐：
- 主锁文件：uv.lock
- 标准导出：pylock.toml
理由：
- uv 原生支持锁定、同步、导出；
- uv 可把 uv.lock 导出为 requirements.txt、pylock.toml 与 CycloneDX SBOM；
- pylock.toml 是标准化可复现格式，更适合归档与互操作。
6.3 DevKit 受支持命令语义
建议正式定义：
devkit deps resolve
- 读取 pyproject.toml
- 生成或更新 uv.lock
- 验证 build-system 与依赖声明一致性
devkit deps sync
- 使用 DevKit 托管解释器
- 按 uv.lock 同步本地项目环境
devkit deps export
导出：
- pylock.toml
- requirements.txt（带 hashes，供审计/企业兼容/离线安装使用）
devkit deps doctor
检查：
- 当前环境是否偏离锁
- 是否包含未锁定 direct URL / Git 依赖
- 是否存在仅开发态可用、不可发布的 editable 依赖
- 是否存在与目标平台不兼容的依赖分支
6.4 DevKit 工具选型原则
推荐 uv 为主、哈希 requirements 导出为辅。
理由：
- uv 推荐以 pyproject.toml 作为声明入口，并支持锁与导出；
- uv 支持把锁文件导出为 requirements.txt、pylock.toml 和 CycloneDX；
- uv 支持多环境解析，对你未来的多平台构建更合适；
- pip-tools 的 pip-compile --generate-hashes 仍然有价值，适合作为 hash-pinned requirements 导出路径。
因此本规范建议：
- DevKit 内核：uv
- 兼容导出/企业复核：hash-pinned requirements
- 是否内部用 pip-tools 生成 requirements：可作为实现细节，不上升为架构强绑定

---
7. 构建态冻结规范
7.1 Build Pipeline 必须重新验证开发态锁
平台不得直接信任开发者提交的锁文件，而必须：
1. 校验 pyproject.toml 与锁文件一致性；
2. 校验依赖来源策略；
3. 校验哈希完整性；
4. 校验发布目标平台的兼容性；
5. 重新物化为平台认可的冻结资产。
这符合你现有架构里“平台控制依赖解析过程、不允许浮动版本进入可发布构建”的原则。 Agent Store 技术架构
7.2 Build Pipeline 的 Python 依赖阶段
建议把现有 freeze_deps 拆成：
1. Validate Source Dependency Declaration
2. Verify Dev Lock
3. Freeze Build Dependencies
4. Freeze Runtime Dependencies
5. Build / Collect Wheels
6. Generate Wheelhouse
7. Hash All Runtime Assets
8. Attach SBOM / Provenance
7.3 构建时依赖必须独立冻结
这一点必须写死。
只冻结 runtime deps 而不冻结 build deps，会导致：
- 同一 source lock 在不同时间构建出不同 wheel
- mypyc / Cython / setuptools / maturin 等 backend 行为漂移
- 平台无法解释“为什么 digest 变了”
所以规范要求：
- build-system.requires 及其传递依赖必须进入 build lock
- 构建 backend 版本必须显式记录
- 任何 native extension build 所依赖的 Python build tools 必须进入 provenance
7.4 多平台变体
若包含原生扩展模块或平台相关 wheel，则发布态必须按平台变体产物管理。
至少记录：
- OS
- arch
- python tag
- ABI tag
- platform tag
这不是可选优化，而是 wheel 规范的现实要求。

---
8. 发行态资产规范
8.1 推荐优先级
Built Package 中 Python 依赖资产的推荐顺序：
1. wheelhouse/
2. 预装 site-packages/
3. 其他等价冻结资产
8.2 为什么优先 wheelhouse
wheel 是标准 Python 二进制分发格式，适合：
- 哈希验证
- 离线安装
- 跨平台变体管理
- provenance / SBOM 关联
- PyPA 也将构建 distributions 作为标准做法，而不是鼓励直接靠裸源码安装。
8.3 何时允许预装 site-packages/
仅在满足以下目标时优先考虑：
- 桌面端一键安装体验
- 冷启动速度优先
- 完全离线场景安装简化
即便采用预装 site-packages/，仍必须：
- 具备来源清单
- 具备 hash manifest
- 具备 platform compatibility metadata
- 可追溯到构建输入与构建记录
8.4 Runtime 禁止事项
Runtime 不得：
- 运行时执行 pip install
- 运行时解析 version ranges
- 运行时从索引下载包
- 运行时构建 wheel
- 运行时根据环境“自动补齐依赖”

---
9. 允许与禁止的依赖来源
9.1 允许的发布依赖来源
优先顺序建议：
1. 审核通过的标准索引分发物
2. 平台镜像/缓存后的受控索引分发物
3. 受控 direct URL 资产（仅在策略允许时）
4. 平台内部构建并签名的私有 wheel
9.2 默认禁止的发布依赖来源
除非显式批准，不得进入可发布构建：
- 未锁定 Git HEAD 依赖
- 未锁定 direct URL 依赖
- 本地路径依赖
- editable 安装依赖
- 缺少 hash 的远程分发物
- 发布时才解析的模糊平台条件依赖

---
10. 哈希与可验证性规范
10.1 哈希要求
发布态所有 Python 分发物必须具备：
- 文件级哈希
- 依赖清单哈希
- wheelhouse 总体哈希或 manifest hash
10.2 导出 requirements with hashes
平台应支持导出带 hashes 的 requirements 安装输入。
pip-tools 官方明确支持 pip-compile --generate-hashes。
这一点很有价值，因为它对：
- 企业环境复核
- 离线安装复现
- 供应链审计
- 法务/合规复盘
都更友好。

---
11. 运行时装载规范
11.1 Runtime 输入
Runtime 只接受：
- verified build_manifest
- verified resolution_lock
- verified python_dependency_manifest
- verified wheelhouse/ 或 site-packages/
11.2 Runtime 装载前检查
必须至少检查：
1. package digest
2. signature status
3. provenance status
4. Python 版本兼容性
5. platform / ABI compatibility
6. Core runtime 兼容性
11.3 安装/装载审计
装载动作必须写入审计，至少包含：
- package digest
- selected dependency variant
- verification result
- platform tag / ABI tag
- timestamp

---
12. 对象建议
建议新增以下结构化对象。
12.1 PythonDependencyConfig
PythonDependencyConfig:
  declaration_file: pyproject.toml
  dev_lock_file: uv.lock
  interop_lock_file: pylock.toml?
  export_requirements_with_hashes: true
  build_backend: string
  requires_python: string
  supported_environments: []
12.2 PythonDependencyManifest
PythonDependencyManifest:
  api_version: agentstore/v1
  package_id: string
  package_version: string
  generated_at: timestamp

  declaration_hash: string
  dev_lock_hash: string?
  interop_lock_hash: string?

  build_dependencies:
    lock_ref: string
    overall_hash: string

  runtime_dependencies:
    lock_ref: string
    overall_hash: string

  runtime_asset_mode: WHEELHOUSE | SITE_PACKAGES
  runtime_asset_ref: string
  platform_variants:
    - variant_id: string
      os: string
      arch: string
      python_tag: string
      abi_tag: string
      platform_tag: string
      asset_ref: string
      asset_hash: string
12.3 BuildDependencyLockRef
BuildDependencyLockRef:
  path: string
  hash: string
  backend: string
  backend_version: string

---
13. 失败语义
以下情况必须阻断发布：
1. pyproject.toml 缺失或不合法
2. 开发态锁与声明不一致
3. build dependencies 未冻结
4. runtime dependencies 未冻结
5. hash 不完整
6. 平台 wheel 构建失败
7. 目标平台兼容性校验失败
8. provenance / SBOM 缺失到不可安装等级
以下情况必须阻断运行：
1. signature 校验失败
2. digest 不匹配
3. platform / ABI 不兼容
4. 缺少目标变体资产
5. Runtime 检测到需要在线补装依赖

---
14. 推荐实现姿态
本规范推荐：
- 依赖声明：pyproject.toml
- 开发态锁：uv.lock
- 标准导出：pylock.toml
- 企业兼容导出：requirements.txt with hashes
- DevKit 主引擎：uv
- 发布态依赖资产：wheelhouse 优先
- Runtime：只装载冻结资产，不参与解析/下载/编译

---
15. 设计定位声明
本规范明确反对以下错误目标：
“通过把 Python 代码打成 wheel 或扩展模块，就能把安全问题解决掉。”
这个推论不成立。
wheel/二进制扩展能提高性能、增强封装、提高低门槛复制成本，但不能替代签名、provenance、hash、sandbox、policy gate 这些真正的安全边界。