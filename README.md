# 巴芒大道

学习兼纪念站。用我们自己的话，把巴菲特、芒格、段永平几条可以反复重读的价值投资道理讲清楚，并指回可核的出处。

在线：[okaku1001.github.io/bamang-dadao](https://okaku1001.github.io/bamang-dadao/)

这不是全文资料库，也不构成投资建议。公开页只用短引文，并标明说话人、年份或场合、出处与核验状态。股东信、问答录和出版书的全文不进入本仓库。视觉与结构约定见 [DESIGN.md](DESIGN.md)。

## 本地构建

```bash
python3 scripts/build.py
```

产物在 `docs/`，可用任意静态服务器预览，例如：

```bash
python3 -m http.server -d docs 8080
```

正文写在 `content/`，模板与样式在 `scripts/build.py`、`static/`。不要把构建脚本改成会覆盖 `content/` 的生成器。

## 发布

GitHub Pages 使用 `main` 分支的 `/docs`。普通 push，不强制覆盖。请勿把本站部署到旧的 Cloudflare Pages 项目 `bamang-library`。
