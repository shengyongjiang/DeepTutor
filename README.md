<div align="center">

<img src="assets/figs/logo/color-full.png" alt="DeepTutor" width="380">

<h1>DeepTutor · AI Course Learning Edition</h1>

**面向真实大学课程的 AI 学习工作台** — 基于 [HKUDS/DeepTutor](https://github.com/HKUDS/DeepTutor) 的个人增强版

[Apache-2.0](LICENSE) · [课程地图设计](docs-for-dev/COURSE_MAP.md) · [课程导入脚本](scripts/import_study_space_course_map.py) · [开发文档](docs-for-dev/README.md)

</div>

---

本仓库是 [HKUDS/DeepTutor](https://github.com/HKUDS/DeepTutor) 的个人分支，目标很具体：**把 DeepTutor 本来就很强的 agentic 学习能力，接到一门课从头到尾的完整流程上**。

上游能力一个都不删 —— RAG 对话、Mastery Path（掌握路径）、Immersive Reading（沉浸阅读）、Practice（练习题库）、Notebook（笔记）、Calendar / Task Board —— 全部按原样使用；本分支只在其上补一层「课程」视图：课程地图、单讲聚合页、以及把每一讲和原生对象（MasteryTopic / Reading / Practice / Notebook）绑定起来的数据导入工具。新增代码全部落在独立目录与独立路由里，对上游已有文件的改动集中在侧边栏、命令面板、模块清单这几个挂点上，方便长期跟随 `upstream/main`。

## ✨ What's Added in This Fork（核心增强功能）

### 1. 课程地图 · `/course`

按模块 / 周组织一门大学课程的全部讲次，每行直接给出这一讲的状态与素材密度（video / slides / readings / questions / mastery 徽标）：

- **状态筛选**：全部 · 有 Slides · 进行中与卡点 · 已完成 · 未开始
- **整体进度**：讲次数、幻灯片页数、论文数、题目数，以及 `已完成 / 总数`
- **入口按 Space 条件显示**：只有导入了课纲的 Space 才出现「课程地图」——Modern（默认分类侧边栏）与 Classic 侧边栏都在 Chat 下方给出入口，没有课纲的 Space 侧边栏保持不变
- **与原生导航一致**：顶部 `PageBar` 面包屑、`⌘K` 全局命令面板同样只在有课纲时提供 `/course`

### 2. 单讲聚合页 · `/course/lectures/<n>`

一屏走完一讲的完整闭环：

- **多语言视频**：官方 YouTube 原课、英文原声、中文精讲，任一存在即可播放，并支持「看完」打卡
- **幻灯片逐页大纲**：点击任意一页 → DeepTutor 原生 **Immersive Reading** 精准跳页（`?material=<id>&page=N`），边看边问 AI；未入库的讲次自动退回原始 PDF 的 `#page=N` 链接
- **必读 / 选读论文与作业**：沉浸阅读直达、页数标注、1–5★ 评分与阅读状态（未读 / 已读 / 重读 / 无需重读）
- **学习状态**：未开始 / 进行中 / 已完成 / 卡点，外加视频 · Slides · 笔记三项打卡
- **原生学习闭环**：一键跳到这一讲已绑定的 `MasteryTopic`（推荐 1 Lecture = 1 Learning Target）、`Practice` 分类、`Notebook` 与 `Chat`

### 3. 低侵入架构

- 后端：`deeptutor/services/course_map/`（模型 / 存储 / 视图）+ `deeptutor/api/routers/course_map.py`，由 `deeptutor/modules/manifests/server.json` 以 `/api/course-map` 前缀注册
- 存储：Space 级 JSON —— `<space>/workspace/courses/course_map.json`（导入后只读）与 `course_progress.json`（学习者状态，唯一被 API 写入的文件）；进度写入是 merge 语义，两次连点不会互相覆盖
- 前端：独立 `/course` 路由 + `web/components/course-map/`，文案自带中英两份，不污染共享语言包
- 上游文件只做**挂点式**改动（侧边栏多一个条件入口、命令面板多一条 `⌘K` 结果），细节见 [docs-for-dev/COURSE_MAP.md](docs-for-dev/COURSE_MAP.md)

### 4. 课程数据幂等导入

`scripts/import_study_space_course_map.py` 把一个课程数据包导入到指定 Space：写 `course_map.json`，首次导入时从同步快照 seed `course_progress.json`，并自动关联该 Space 里已有的 MasteryTopic（按 `L01` 前缀匹配）、Reading 集合与材料、Practice 分类与 Notebook。输入全部只读，`--dry-run` 是默认行为。

## 🚀 Quick Start

### 生产镜像（Production）

```bash
git clone https://github.com/shengyongjiang/DeepTutor.git
cd DeepTutor

docker build -t deeptutor-local .

docker run -d --name deeptutor \
  -p 127.0.0.1:3782:3782 \
  -p 127.0.0.1:8001:8001 \
  -v deeptutor-data:/app/data \
  deeptutor-local
```

- 前端 `http://localhost:3782`，后端 `http://localhost:8001`（`/health/ready` 是容器 healthcheck 打的探针）
- 所有持久化都在 `/app/data` 一个目录里（运行时设置、workspace、知识库、课程地图都在里面），挂一个卷即可备份
- 首次启动后在 Web 的 Settings 里配置模型 provider，或直接编辑 `data/user/settings/model_catalog.json`
- 依赖里已固定 `opentelemetry-api>=1.44.0,<1.46`：FastAPI 的 ASGI telemetry 仍按位置参数调用 `get_logger()`，而 1.46 把它改成了 keyword-only，放开上限会让每个请求都 500

### CLI 登录 / 校验 provider

不用 Web 界面时，用 `deeptutor provider login` 完成 provider 认证：

```bash
deeptutor provider login openai-codex      # 执行 OpenAI Codex OAuth 登录
deeptutor provider login github-copilot    # 通过 GitHub 设备授权登录 Copilot
deeptutor provider login codebuddy         # 校验 CodeBuddy SDK 登录；未登录时打开登录入口
```

Provider auth (`openai-codex` OAuth login; `github-copilot` GitHub device login; `codebuddy` validates CodeBuddy SDK auth and starts login when needed)

凭据只写进 `<DeepTutor home>/data/system/user-secrets/`，与 Web 设置页共用，不落进模型配置；Codex 的 `localhost` callback 在远程部署时需要 SSH 隧道（见 [deeptutor_cli/README.md](deeptutor_cli/README.md)），在 Docker 里跑则改用[临时 Codex OAuth 桥](docs-for-dev/CONTAINERIZATION.md#temporary-local-codex-oauth-bridge)。

### 热更新开发模式（Docker Dev Mode）

不要为每次改代码重建镜像 —— `Dockerfile` 的 `development` 阶段用 supervisord 同时跑 `uvicorn --reload` 和 `next dev`，源码用 bind mount 挂进去就生效：

```bash
docker build --target development -t deeptutor-dev .

docker run -d --name deeptutor-dev \
  -p 127.0.0.1:3782:3782 -p 127.0.0.1:8001:8001 \
  -v "$PWD/deeptutor":/app/deeptutor:ro \
  -v "$PWD/deeptutor_cli":/app/deeptutor_cli:ro \
  -v "$PWD/scripts":/app/scripts:ro \
  -v "$PWD/web/app":/app/web/app:ro \
  -v "$PWD/web/components":/app/web/components:ro \
  -v "$PWD/web/features":/app/web/features:ro \
  -v "$PWD/web/lib":/app/web/lib:ro \
  -v "$PWD/web/hooks":/app/web/hooks:ro \
  -v "$PWD/web/context":/app/web/context:ro \
  -v "$PWD/web/i18n":/app/web/i18n:ro \
  -v "$PWD/web/locales":/app/web/locales:ro \
  -v "$PWD/web/public":/app/web/public:ro \
  -v "$PWD/data":/app/data \
  deeptutor-dev
```

只挂源码子树、不挂整个 `web/` 是有意的：镜像里已经装好 `node_modules`，`.next` 也由容器自己写，热更新不会被打断。要改成整目录 `-v "$PWD/web":/app/web`，必须再补两个具名卷，否则宿主机的空目录会盖住镜像里的依赖与构建缓存：

```bash
  -v deeptutor-web-node-modules:/app/web/node_modules \
  -v deeptutor-web-next:/app/web/.next
```

具名卷首次是空的，所以第一次启动后要在容器里装一次前端依赖：`docker exec deeptutor-dev bash -lc 'cd /app/web && npm ci --legacy-peer-deps'`。

仓库里也有等价的 compose 覆盖文件：`python scripts/docker_compose.py -f docker-compose.yml -f docker-compose.dev.yml up`。

### 导入课程地图

```bash
# 先对账：只打印每门课匹配到的 Space、讲次/幻灯片页数、命中多少个原生对象
python3 scripts/import_study_space_course_map.py \
  --source-dir /path/to/course-data/viewer/data \
  --data-root /path/to/deeptutor/data \
  --sync-file /path/to/course-data/.data/<user>.json \
  --dry-run

# 表格读对了再落盘（同时复制 slide PDF 到 Space 内）
python3 scripts/import_study_space_course_map.py \
  --source-dir /path/to/course-data/viewer/data \
  --data-root /path/to/deeptutor/data \
  --sync-file /path/to/course-data/.data/<user>.json \
  --apply
```

三个路径也可以用环境变量给：`STUDY_SPACE_DATA_DIR`、`DEEPTUTOR_DATA_ROOT`、`STUDY_SPACE_SYNC_FILE`。常用开关：`--space <slug>=<workspace_id>` 把课程钉到某个 Space、`--only <slug,...>` 只导指定的课、`--no-slides` 跳过 PDF 复制、`--overwrite-progress` 覆盖已有学习进度（默认保留）。写进 `course_map.json` 的 slide 路径是容器内形式（默认 `/app/data`，可用 `--container-data-root` 改），这样 `原始 PDF` 链接在容器里也能点开；导入完成后刷新 `/course` 即可。

## 🔄 Syncing with Upstream（跟随上游 `HKUDS/DeepTutor`）

本分支只在既有挂点上加东西，所以同步是常规 merge，不是 rebase 打架：

```bash
git remote add upstream https://github.com/HKUDS/DeepTutor.git   # 只做一次
git fetch upstream
SYNC=sync/upstream-$(date +%Y%m%d)
git switch -c "$SYNC" main
git merge upstream/main
```

冲突几乎只出现在两个地方，处理方式固定：

```bash
# README 永远用本分支的版本：这里的 README 讲的是这个 fork
git checkout --ours README.md && git add README.md
# 课程地图相关的挂点（侧边栏 / 命令面板 / 模块清单）按语义手工合并，
# 上游若重排了导航，以「有课纲的 Space 才显示 /course」为准
git commit -m "chore: sync with upstream" && git push -u origin "$SYNC"
```

合并后跑一遍 `pytest -q tests deeptutor/learning/tests` 与 `cd web && npm run test:unit`，再手动打开一次 `/course` 和 `/course/lectures/1`，确认两个入口都在。

## 🗺️ Roadmap

- **课程驾驶舱与学习热力图**：把逐讲打卡汇总成周视图与热力图，一眼看出断档在哪一周
- **学科概念图谱**：把各讲的 concepts 抽成可跳转的先修/后继图，定位「卡点」到底是哪一页没懂
- **逐页 Slides 全文检索**：幻灯片按页入库做混合检索，直接跳到答案所在的那一页

## 🙏 Credits & License

- 上游项目：[**HKUDS/DeepTutor**](https://github.com/HKUDS/DeepTutor) —— 本仓库的全部 agentic 学习能力（Chat / Mastery Path / Immersive Reading / Practice / Notebook / Calendar / Task Board）都来自它，请优先给上游点 star
- 课程地图、单讲聚合页与课程导入脚本是本分支新增的部分，设计与接口见 [docs-for-dev/COURSE_MAP.md](docs-for-dev/COURSE_MAP.md)
- 上游的多语言 README（CN / TW / JA / ES / FR / AR / RU / HI / PT / TH / PL）仍保留在 [assets/README/](assets/README/)
- 许可证：[Apache License 2.0](LICENSE)，与上游一致，本仓库保持原文件不变
