import os
os.makedirs('docs', exist_ok=True)
os.makedirs('docs/guide', exist_ok=True)
os.makedirs('.vitepress', exist_ok=True)

with open('docs/index.md', 'w') as f:
    f.write("""---
layout: home
hero:
  name: MobileFlow AI
  text: LLM-Driven Mobile Automation
  tagline: Lightweight, model-agnostic framework. Describe tasks in natural language, LLM decides, Appium executes.
  actions:
    - theme: brand
      text: Get Started
      link: /guide/
    - theme: alt
      text: GitHub
      link: https://github.com/wholegale39/mobileflow-ai
features:
  - title: LLM Decision Chain
    details: Memory replay → RAG semantic recall → Skill matching → LLM online decision. Zero heavy deps.
  - title: Self-Healing
    details: Action fails → screenshot → visual analysis → LLM re-plans → retry verified.
  - title: Pure Vision Click
    details: No UI tree? Model identifies element coordinates directly.
  - title: Assertions
    details: Element existence, visual visibility, memory, network — unified AssertionFailed.
  - title: Test Data Factory
    details: Boundaries, parametrize, generators, data tables.
  - title: LLM Test Gen
    details: One-line requirement → validated skill YAML.
---
""")

with open('docs/guide/index.md', 'w') as f:
    f.write("""---
layout: doc
---
# Quick Start

```bash
git clone https://github.com/wholegale39/mobileflow-ai.git
cd mobileflow-ai
python3 -m venv .venv && source .venv/bin/activate
pip install -e .

export MOBILEFLOW_BASE_URL=https://token.sensenova.cn/v1
export MOBILEFLOW_API_KEY=sk-xxx
export MOBILEFLOW_MODEL=glm-5.2

appium --base-path /wd/hub
mobileflow run "打开微信，给文件传输助手发一条'你好'"
```

## Architecture
[Architecture details from README](/architecture)

## Core Capabilities
[Core capabilities table](/core-capabilities)

## API Reference
- [CLI](/cli)
- [Agent](/agent)
- [Driver](/driver)
- [LLM Client](/llm)
- [Vision](/vision)
- [Memory](/memory)
- [Planner](/planner)
- [Recoverer](/recoverer)
- [Skills](/skills)
- [Assertions](/assertions)
- [Test Data](/testdata)
- [Use Case Gen](/usecase)
- [Reports](/report)
- [Config](/config)
- [Wait Strategy](/wait-strategy)

## Testing
```bash
pytest                       # 193 tests
pytest --cov=mobileflow      # Coverage
ruff check mobileflow        # Lint (zero warnings)
python -m build --wheel      # Build wheel
```
""")

with open('docs/architecture.md', 'w') as f:
    f.write("""---
layout: doc
---
# Architecture

```
User Instruction (Natural Language)
  ↓
Decision Chain: Stable Memory Replay → RAG Semantic Recall → Skill Matching → LLM Online Decision
  ↓ JSON Action
Appium Wrapper (click/input/swipe/back/scroll/open_app/visual click/assertion)
  ↓ WebDriver Protocol
Device (Android/iOS Emulator/Real Device/Cloud)
  ↑ Observation Feedback
UI Tree (XML) → Compressed Text → LLM          ← Main Channel (text-decidable)
Screenshot → Multimodal Model Description/Coords  ← Vision Channel (--vision, optional)
```
""")

with open('docs/core-capabilities.md', 'w') as f:
    f.write("""---
layout: doc
---
# Core Capabilities

| Capability | Description |
|---|---|
| Three-Layer Decision Chain | Stable Memory (fast) > RAG Semantic (generalize) > Skills (accurate) > LLM Online (general) |
| Self-Healing | Auto screenshot → visual analysis → LLM re-plan → retry verified |
| Pure Vision Click | Model identifies element coords directly when no UI tree |
| Assertions | Element exists / visual visible / memory / network — unified AssertionFailed |
| Test Data Factory | `Boundaries` edge cases, `Parametrize` Cartesian, `Factory` generators |
| LLM Test Gen | One-line requirement → validated skill YAML |
| Engineering Reports | `--report dir` → summary.json + Allure |
| Launch Validation | Missing key/unwritable path caught at startup (exit 2, zero token) |
""")

with open('docs/cli.md', 'w') as f:
    f.write("""---
layout: doc
---
# CLI Reference

```bash
mobileflow run "task description" [--dry-run] [--vision] [--trace PATH] [--report DIR]
mobileflow skills list
mobileflow skills add skill.yaml
mobileflow memory
```
""")

with open('.vitepress/config.ts', 'w') as f:
    f.write("""import { defineConfig } from 'vitepress'

export default defineConfig({
  title: 'MobileFlow AI',
  description: 'LLM-Driven Mobile Automation Framework',
  srcDir: '../docs',
  themeConfig: {
    nav: [
      { text: 'Guide', link: '/guide/' },
      { text: 'API', link: '/cli' },
      { text: 'GitHub', link: 'https://github.com/wholegale39/mobileflow-ai' }
    ],
    sidebar: {
      '/guide/': [
        { text: 'Quick Start', link: '/guide/' },
        { text: 'Architecture', link: '/architecture' },
        { text: 'Core Capabilities', link: '/core-capabilities' }
      ],
      '/': [
        { text: 'CLI', link: '/cli' }
      ]
    },
    socialLinks: [
      { icon: 'github', link: 'https://github.com/wholegale39/mobileflow-ai' }
    ],
    footer: {
      message: 'Released under the MIT License.',
      copyright: 'Copyright © 2024-present wholegale39'
    }
  }
})
""")