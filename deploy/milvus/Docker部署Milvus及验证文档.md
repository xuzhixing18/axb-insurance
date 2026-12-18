# Docker部署Milvus及验证文档

## 1. 概述

本文档记录了在 Linux 环境下使用 Docker Compose 部署 **Milvus Standalone (v3.0.7)** 向量数据库，并集成 **Attu (v3.0.0)** 可视化管理工具的完整过程、遇到的问题及最终验证方法。

### 1.1 核心组件与端口规划

| **组件**                | **镜像版本**                                      | **容器名**             | **端口映射**                  | **用途说明**                              |
| --------------------- | --------------------------------------------- | ------------------- | ------------------------- | ------------------------------------- |
| **Milvus Standalone** | `milvusdb/milvus:v3.0.7`                      | `milvus-standalone` | `19530:19530` `9091:9091` | 向量数据库核心服务（gRPC/REST API）及内置监控/WebUI端口 |
| **Etcd**              | `quay.io/coreos/etcd:v3.5.25`                 | `milvus-etcd`       | 内部通信                      | 存储 Milvus 元数据                         |
| **MinIO**             | `milvusdb/minio:RELEASE.2024-12-18T13-15-44Z` | `milvus-minio`      | `9000:9000` `9001:9001`   | 对象存储（API 9000 / 控制台 9001）             |
| **Volume Init**       | `milvusdb/milvus:v3.0.7`                      | -                   | 无                         | 一次性初始化宿主机挂载目录权限                       |
| **Attu**              | `zilliz/attu:v3.0.0`                          | `milvus-attu`       | `8000:3000`               | Milvus 可视化管理 GUI                      |

### 1.2 工作目录与数据持久化

工作目录：`/data/containers/milvus`

默认持久化路径（相对于工作目录）：

* Milvus 数据：`./volumes/milvus`
* Etcd 元数据：`./volumes/etcd`
* MinIO 对象数据：`./volumes/minio`

***

## 2. 环境前提条件

**1）硬件要求**：

* CPU：4 核及以上
* 内存：8 GB 以上

**2）软件要求**：

* Linux 系统（本环境为 root 用户操作）
* Docker 19.03+。
* Docker Compose 插件 V2+（使用 `docker compose` 命令，而非旧版 `docker-compose`）。

***

## 3. 部署操作步骤

### 3.1 创建目录并下载官方配置

```bash
mkdir -p /data/containers/milvus
cd /data/containers/milvus

wget https://github.com/milvus-io/milvus/releases/download/v3.0.7/milvus-standalone-docker-compose.yaml -O docker-compose.yaml
```

校验文件完整性：

```bash
sha256sum docker-compose.yaml
# 实际输出：
# 76e63e6ce7d4a205ee11408ebea2ab48d992b0c7884fb6e21509bdc9d3008cc4  docker-compose.yaml
```

### 3.2 集成 Attu 到 `docker-compose.yaml`

因为 Attu 与 Milvus 在同一 Compose 网络下，可直接通过服务名 `standalone:19530` 访问 Milvus。

修改后的完整 `docker-compose.yaml`（已移除过时的 `version` 字段并修复语法）：

```yaml
x-milvus-image: &milvus-image milvusdb/milvus:v3.0.7

services:
  milvus-volume-init:
    image: *milvus-image
    user: "0:0"
    network_mode: none
    read_only: true
    restart: "no"
    entrypoint: ["/bin/sh", "-c"]
    command:
      - |
        set -eu
        uid="$$(id -u milvus)"
        gid="$$(id -g milvus)"
        marker="/var/lib/milvus/.milvus-volume-owner-$${uid}-$${gid}"
        if [ ! -e "$${marker}" ]; then
          echo "Preparing /var/lib/milvus for $${uid}:$${gid}"
          chown -R "$${uid}:$${gid}" /var/lib/milvus
          touch "$${marker}"
          chown "$${uid}:$${gid}" "$${marker}"
        fi
    volumes:
      - ${DOCKER_VOLUME_DIRECTORY:-.}/volumes/milvus:/var/lib/milvus

  etcd:
    container_name: milvus-etcd
    image: quay.io/coreos/etcd:v3.5.25
    environment:
      - ETCD_AUTO_COMPACTION_MODE=revision
      - ETCD_AUTO_COMPACTION_RETENTION=1000
      - ETCD_QUOTA_BACKEND_BYTES=4294967296
      - ETCD_SNAPSHOT_COUNT=50000
    volumes:
      - ${DOCKER_VOLUME_DIRECTORY:-.}/volumes/etcd:/etcd
    command: etcd -advertise-client-urls=http://etcd:2379 -listen-client-urls http://0.0.0.0:2379 --data-dir /etcd
    healthcheck:
      test: ["CMD", "etcdctl", "endpoint", "health"]
      interval: 30s
      timeout: 20s
      retries: 3

  minio:
    container_name: milvus-minio
    image: milvusdb/minio:RELEASE.2024-12-18T13-15-44Z
    environment:
      MINIO_ACCESS_KEY: minioadmin
      MINIO_SECRET_KEY: minioadmin
    ports:
      - "9001:9001"
      - "9000:9000"
    volumes:
      - ${DOCKER_VOLUME_DIRECTORY:-.}/volumes/minio:/minio_data
    command: minio server /minio_data --console-address ":9001"
    healthcheck:
      test: ["CMD", "mc", "ready", "local"]
      interval: 30s
      timeout: 20s
      retries: 3

  standalone:
    container_name: milvus-standalone
    image: *milvus-image
    command: ["milvus", "run", "standalone"]
    security_opt:
      - seccomp:unconfined
    environment:
      MINIO_REGION: us-east-1
      ETCD_ENDPOINTS: etcd:2379
      MINIO_ADDRESS: minio:9000
    volumes:
      - ${DOCKER_VOLUME_DIRECTORY:-.}/volumes/milvus:/var/lib/milvus
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:9091/healthz"]
      interval: 30s
      start_period: 90s
      timeout: 20s
      retries: 3
    ports:
      - "19530:19530"
      - "9091:9091"
    depends_on:
      milvus-volume-init:
        condition: service_completed_successfully
      etcd:
        condition: service_started
      minio:
        condition: service_started

  attu:
    image: zilliz/attu:v3.0.0
    container_name: milvus-attu
    restart: unless-stopped
    environment:
      MILVUS_URL: "standalone:19530" # 注意：含冒号的值必须加引号
    ports:
      - "8000:3000"
    depends_on:
      - standalone

networks:
  default:
    name: milvus
```

### 3.3 配置 Docker 凭证存储（Linux 无头环境）

在 Linux 环境下需确保 `~/.docker/config.json` 未指向 Windows/桌面版凭证助手。推荐配置为禁用凭证存储（拉取公开镜像无需登录）：

```bash
cat ~/.docker/config.json
```

内容设置为：

```json
{
  "credsStore": "none"
}
```

> 如果文件不存在，可直接执行 `mkdir -p ~/.docker && echo '{"credsStore": "none"}' > ~/.docker/config.json`。

### 3.4 启动服务

```bash
sudo docker compose up -d
```

***

## 4. 遇到的问题及解决方案汇总

| **序号** | **报错现象**                                                                                                       | **根本原因**                                                                                                      | **解决方案**                                                                          |
| ------ | -------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| **1**  | `yaml: line 92, column 35: mapping values are not allowed in this context`                                     | 在 `attu.environment` 中写 `MILVUS_URL: standalone:19530`，未加引号导致 YAML 将第二个冒号误判为映射结构                              | 将值用双引号包裹：`MILVUS_URL: "standalone:19530"`，或改用列表语法 `- MILVUS_URL=standalone:19530` |
| **2**  | `error getting credentials - err: exec: "docker-credential-desktop.exe": executable file not found in $PATH`   | `~/.docker/config.json` 中残留 `"credsStore": "desktop"`（Windows Docker Desktop 配置被同步或残留），Linux 下无该可执行文件         | 修改 `~/.docker/config.json`，删除 `credsStore` 或改为其他方式                                |
| **3**  | `error getting credentials - err: exec: "docker-credential-secretservice": executable file not found in $PATH` | 将 `credsStore` 改为 `"secretservice"` 后，Linux 服务器无图形界面/未安装 `docker-credential-secretservice` 或未运行 GNOME Keyring | 将 `credsStore` 设为 `"none"` 或直接删除该字段，使用明文/base64 存于本地配置即可                          |
| **4**  | `WARN[0000] ... the attribute 'version' is obsolete, it will be ignored`                                       | Compose V2 规范已废弃顶层 `version` 字段                                                                               | 仅警告不阻塞；直接删除 `docker-compose.yaml` 首行的 `version: '3.5'` 即可消除                       |

***

## 5. 部署验证

### 5.1 检查容器运行状态

```bash
sudo docker compose ps
```

预期结果：

* `milvus-etcd`：`Up (healthy)`
* `milvus-minio`：`Up (healthy)`
* `milvus-standalone`：`Up (healthy)`（启动需约 30\~90 秒）
* `milvus-attu`：`Up`
* `milvus-volume-init`：`Exited (0)`（一次性初始化任务正常退出）

### 5.2 健康检查与端口验证

```bash
# Milvus 健康检查
curl -f http://localhost:9091/healthz

# 查看端口监听
ss -tulnp | grep -E '19530|9091|8000|9000|9001'
```

### 5.3 内置 WebUI 验证（零配置）

Milvus 自带可观测性 WebUI，浏览器访问：

```text
http://<宿主机IP>:9091/webui/
```

可查看运行指标、节点状态、集合元信息。

### 5.4 Attu GUI 初始化与连接验证

1. 浏览器访问：`http://<宿主机IP>:8000`
2. **首次创建 Attu 管理员账号**（Attu 自身登录凭证，无默认账密）：
   * **Username or email**：自定义，如 `admin`
   * **Password**：必须满足 8\~128 位，且在大写字母、小写字母、数字、符号四类中至少包含三类（例如：`Milvus@2026`）
   * 点击 **Create admin** 完成初始化。创建后公开注册自动禁用。
3. **连接 Milvus 实例**：
   * 在 Attu 连接界面填写 Milvus 地址：`standalone:19530`（或宿主机IP:19530）
   * Milvus 用户名/密码：默认未开启鉴权，留空即可。

> **注意区分**：Attu 管理员账号仅用于登录 Attu 工具本身；连接 Milvus 时填写的是 Milvus 数据库认证信息。

***

## 6. 常用命令

```bash
# 停止服务（保留容器与数据）
sudo docker compose stop

# 停止并删除容器（保留 volumes 数据）
sudo docker compose down

# 查看实时日志
sudo docker compose logs -f standalone

# 彻底清空所有数据（谨慎操作）
sudo docker compose down
sudo rm -rf ./volumes
```

​
