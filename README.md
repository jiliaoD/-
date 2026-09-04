# 绘圈 · 二次元图片收藏站

个人 + 好友的图片收藏展示网站，带评论、收藏、热度排序、管理后台，手机自适应。

## 技术栈
- 后端：Python FastAPI + Uvicorn
- 数据库：SQLite（`data/picwall.db`）
- 前端：服务端渲染 Jinja2 + 原生 HTML/CSS/JS
- 部署：systemd + Nginx 反向代理

## 访问
- 公网：http://43.138.168.160/
- 首页画廊：`/`
- 图片详情：`/image/{id}`
- 管理后台：`/admin`（需管理员登录）

## 账号
- 管理员：`admin` / `admin123456`（⚠️ 请登录后尽快在数据库里改掉，或删掉重建）
- 演示成员：`阿鹿` `小夜` `桃子`，密码均为 `123456`
- 说明：第一个注册的用户会自动成为管理员

## 常用命令
```bash
sudo systemctl start picwall      # 启动
sudo systemctl stop picwall       # 停止
sudo systemctl restart picwall    # 重启
sudo systemctl status picwall     # 查看状态
journalctl -u picwall -f          # 查看日志
```

## 目录结构
```
/home/ubuntu/picwall/
├── app/            # 应用代码(路由/模板/静态资源)
├── uploads/        # 用户上传图片(按年/月分目录+缩略图)
├── data/           # SQLite 数据库
├── venv/           # Python 虚拟环境
├── seed_demo.py    # 演示数据初始化
└── README.md
```

## 管理维护
- 上传图片：登录后 `/upload`，支持 JPG/PNG/WebP/GIF，单张 ≤10MB，自动生成 WebP 缩略图
- 排序：管理后台 `/admin` 可设全站默认排序（热度/最新/精选/随机），并可对单图置顶/删除
- 备份：直接备份 `data/picwall.db` 和 `uploads/` 目录即可

## HTTPS（后续建议）
需要域名 + 在腾讯云解析到本机后，执行：
```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d 你的域名
```
无域名时目前走 HTTP。
