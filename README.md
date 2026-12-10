# 彩窗投影片编带解析与装框验收

## 本地使用

台账使用 Python 3.11 标准库。请从工程目录运行。

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m prismlamp --db /tmp/window-class.sqlite demo
PYTHONPATH=src python3 -m prismlamp --db /tmp/window-class.sqlite view verify ClassReceipt
PYTHONPATH=src python3 -m prismlamp --db /tmp/window-class.sqlite export ExampleSlide light /tmp/classroom.ppm
PYTHONPATH=src python3 -m prismlamp bench --runs 10 --chunk 7
PYTHONPATH=src python3 -m prismlamp fuzz --cases 40
```

示例使用 `examples/ordinary.cf` 制作一张有四个孔位的彩窗片，完成挂框与验灯。`demo` 可在同一账本重跑。`export` 写新 PPM 文件供离线看样，已有文件会保留原样。

- 提交表单用 `submit 表单 文件.json`，查阅用 `view 视图 [编号]`。关键入口和字段见[装框表单](docs/SPEC.md)。
- 本地服务用 `PYTHONPATH=src python3 -m prismlamp --db /tmp/window-class.sqlite serve`。`/healthz` 检查台账，`/forms` 提供入口。`POST /exhibit/<表单>` 接收 JSON，`GET /exhibit/<视图>/<编号>` 返回 JSON。

## Docker 启动

```sh
docker compose up --build
```

默认发布 `127.0.0.1:19830`。台账存入 `slidebooks` 卷。
