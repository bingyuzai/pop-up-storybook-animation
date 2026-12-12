# 立体绘本动画技能

一个用于制作故事驱动的立体纸艺绘本动画的 Codex 技能。它把分镜、角色一致性、独立纸片素材、场景展开、翻页、镜头跟随与 MP4 导出整理成可复用的工作流。

## 安装到 Codex

在 Codex 中使用技能安装器，提供此仓库地址和仓库根目录：

> 使用 `$skill-installer` 从 `https://github.com/bingyuzai/pop-up-storybook-animation` 的根目录安装技能。

安装后，在新的对话中使用 `$pop-up-storybook-animation`。如果技能列表没有立即刷新，请重新打开 Codex。

## 功能与结构

- `SKILL.md`：故事设计、素材制作、场景编排与成片检查流程。
- `references/asset-generation.md`：逐页素材清单、角色一致性、地面和独立透明景物的生成步骤、提示词模板，以及素材检查与配置映射。
- `references/production-workflow.md`：从故事拆分、素材生成与检查、时间线编排、试片修正到最终验证的完整流程。
- `references/acting-and-shots.md`：分件素材与简单关节、不同景别的叙事安排、从外景进入室内的连续性。
- `scripts/render_book.py`：根据 JSON 配置、独立透明 PNG、页面地面插画和可选音轨，渲染翻页、可选分件关节动画与手动关键帧镜头。
- `scripts/review_story.py`：检查素材和时间线并生成动作、字幕与翻页采样图，仍需人工检查画面叙事与角色接触。
- `scripts/make_smoke_demo.py`：生成用于验证环境的简单测试素材；正式影片应使用合适的插画素材。
- `references/renderer.md`：配置格式、渲染命令、依赖和限制。
- `references/case-study.md` 与 `references/case-code/`：刺猬邮差案例的经验和原始关键代码。

渲染器使用 Python、NumPy、OpenCV、Pillow 和 imageio-ffmpeg。默认以 1600×900 合成，再输出 1920×1080、24 fps MP4。它是纸片式 2.5D 合成，关节为刚性分件，不支持网格变形或自动逆运动学；技能提供素材规划和生成提示词，实际图像须通过当前环境可用的图像生成工具生成，配音与音乐也需要单独准备。生成结果需要检查和修正，不能保证一次完美。原始案例代码用于参考，依赖原案例素材，不是独立运行入口。
