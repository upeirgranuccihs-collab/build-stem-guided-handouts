# Build STEM Guided Handouts

用于生成可打印的中国高中数学、物理、化学导学案的模型无关 Skill。它将内容准备、教材与真题来源追溯、答案审查、实验安全、学生版/教师版同步生成，以及 A4 PDF 排版与逐页验收统一为一套可复现流程。

## 直接下载

- [下载最新版 ZIP](https://github.com/upeirgranuccihs-collab/build-stem-guided-handouts/releases/latest/download/build-stem-guided-handouts.zip)
- 下载后可用 `SHA256SUMS.txt` 核对文件完整性。

## 使用方式

1. 下载并解压 ZIP，保留顶层目录 `build-stem-guided-handouts`。
2. 支持 Skill 目录的工具可将该目录放入其个人 Skills 目录。Codex 的默认位置为 `~/.codex/skills/`。
3. 调用 `$build-stem-guided-handouts`，说明学科、教材版本、章节、课时长度、学生基础与输出要求。
4. 如果模型没有原生 Skill 机制，让模型完整读取 `SKILL.md`，再按 `assets/handout-manifest.schema.json` 生成 manifest，并调用 `scripts/` 中的校验与构建脚本。

## 核心能力

- 教材、课标、真题与本地资料的来源记录和哈希追溯。
- 知识点逐项拆分、整合学习、出口检测与 A/B/C 分层作业。
- 学生版和教师解析版的对应性、答案完整性与泄漏检查。
- 数学、物理、化学的学科规则与化学实验安全门禁。
- 固定 A4 页面、字体、颜色、边距、答题框、分页与续页样式。
- PDF 编译、页面尺寸、空白页、稀疏页、文本覆盖及逐页视觉验收。
- 人教版选择性必修一数学与化学的完整授课进程参考。

## 仓库结构

- `SKILL.md`：完整工作流和强制要求。
- `assets/`：manifest 示例、JSON Schema、LaTeX 模板、样式与工具链锁。
- `references/`：来源、审查、学科、教学与分页规则。
- `scripts/`：manifest 校验、导学案构建、PDF QA 与视觉验收工具。
- `agents/openai.yaml`：可选的 OpenAI/Codex 展示元数据；核心流程不依赖它。

## 验证状态

- Skill 结构校验：通过。
- 数学、化学完整前向生成回归：通过。
- manifest 类型、缺字段、未知字段和安全绕过测试：通过。
- 学生版与教师版 PDF 全页视觉验收：通过。

具体运行环境与文件哈希要求以 `assets/toolchain-lock.json` 和 `SKILL.md` 为准。
