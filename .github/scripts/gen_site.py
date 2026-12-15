import re
import os

# Read README
with open('README.md', 'r') as f:
    readme = f.read()

# Extract hero section (first part before ## 架构)
hero_match = re.search(r'^(.*?)\n## 架构', readme, re.DOTALL)
hero_content = hero_match.group(1) if hero_match else readme[:2000]

# Extract badge line
badge_match = re.search(r'^(.*?)\n\n', readme)
badges = badge_match.group(1) if badge_match else ''

# Extract description
desc_match = re.search(r'\n(轻量级.*?)\n\n', readme, re.DOTALL)
description = desc_match.group(1) if desc_match else 'LLM-Driven Mobile Automation Framework'

# Create HTML
html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>MobileFlow AI - LLM-Driven Mobile Automation</title>
    <meta name="description" content="{description}">
    <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🤖</text></svg>">
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; line-height: 1.6; color: #24292e; background: #f6f8fa; }}
        .hero {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 4rem 2rem; text-align: center; }}
        .hero h1 {{ font-size: 3rem; margin-bottom: 1rem; font-weight: 700; }}
        .hero .tagline {{ font-size: 1.5rem; opacity: 0.9; margin-bottom: 2rem; max-width: 800px; margin-left: auto; margin-right: auto; }}
        .hero .badges {{ margin-bottom: 2rem; }}
        .hero .badges img {{ margin: 0 0.25rem; }}
        .hero .actions {{ display: flex; gap: 1rem; justify-content: center; flex-wrap: wrap; }}
        .hero .btn {{ padding: 0.75rem 1.5rem; border-radius: 6px; text-decoration: none; font-weight: 600; transition: transform 0.2s; }}
        .hero .btn:hover {{ transform: translateY(-2px); }}
        .hero .btn-primary {{ background: white; color: #667eea; }}
        .hero .btn-secondary {{ background: rgba(255,255,255,0.2); color: white; border: 1px solid rgba(255,255,255,0.3); }}
        .features {{ max-width: 1000px; margin: 3rem auto; padding: 0 2rem; display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 2rem; }}
        .feature {{ background: white; padding: 2rem; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }}
        .feature h3 {{ color: #667eea; margin-bottom: 0.5rem; }}
        .feature p {{ color: #586069; }}
        .footer {{ text-align: center; padding: 2rem; color: #586069; font-size: 0.9rem; }}
        .footer a {{ color: #667eea; text-decoration: none; }}
        .footer a:hover {{ text-decoration: underline; }}
    </style>
</head>
<body>
    <header class="hero">
        <h1>MobileFlow AI</h1>
        <p class="tagline">轻量级、LLM 驱动的移动端自动化框架。用自然语言描述任务，LLM 决策，Appium 执行；内置记忆/RAG、失败自愈、断言、用例生成等工程化能力。<strong>零重型依赖</strong>，保持"轻框架、LLM 原生决策"定位。</p>
        <div class="badges">
            {badges}
        </div>
        <div class="actions">
            <a href="https://github.com/wholegale39/mobileflow-ai" class="btn btn-secondary" target="_blank">GitHub</a>
        </div>
    </header>
    <main class="features">
        <div class="feature">
            <h3>LLM Decision Chain</h3>
            <p>Memory replay → RAG semantic recall → Skill matching → LLM online decision. Zero heavy deps.</p>
        </div>
        <div class="feature">
            <h3>Self-Healing</h3>
            <p>Action fails → screenshot → visual analysis → LLM re-plans → retry verified.</p>
        </div>
        <div class="feature">
            <h3>Pure Vision Click</h3>
            <p>No UI tree? Model identifies element coordinates directly.</p>
        </div>
        <div class="feature">
            <h3>Assertions</h3>
            <p>Element existence, visual visibility, memory, network — unified AssertionFailed.</p>
        </div>
        <div class="feature">
            <h3>Test Data Factory</h3>
            <p>Boundaries, parametrize, generators, data tables.</p>
        </div>
        <div class="feature">
            <h3>LLM Test Gen</h3>
            <p>One-line requirement → validated skill YAML.</p>
        </div>
    </main>
    <footer class="footer">
        <p>MobileFlow AI - Released under the MIT License.</p>
        <p><a href="https://github.com/wholegale39/mobileflow-ai" target="_blank">View on GitHub</a></p>
    </footer>
</body>
</html>
'''

os.makedirs('site', exist_ok=True)
with open('site/index.html', 'w') as f:
    f.write(html)
print('Generated site/index.html')