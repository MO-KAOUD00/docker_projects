# Dockerized Flask API

A small Flask REST API packaged into a Docker image. The goal of this project is DevOps practice: writing a `Dockerfile` from scratch, building and running containers, configuring the app through environment variables, and troubleshooting real problems along the way.

---

## Project Structure

```
dockerized-flask-api/
├── app.py              # Flask application
├── requirements.txt    # Python dependencies
├── Dockerfile          # Image build instructions
└── README.md
```

## API Endpoints

| Endpoint | Description | Example response |
|---|---|---|
| `GET /` | Welcome message and app version | `{"message": "Hello from my Dockerized API!", "version": "1.0.0"}` |
| `GET /health` | Health check (useful for Docker healthchecks later) | `{"status": "ok", "time": "..."}` |
| `GET /info` | Container hostname, environment, version | `{"hostname": "a1b2c3d4e5f6", "environment": "development", "version": "1.0.0"}` |
| `GET /add?a=5&b=3` | Adds two numbers | `{"a": 5.0, "b": 3.0, "result": 8.0}` |

## Configuration

The app reads all of its settings from environment variables, so the same image can run in any environment without code changes.

| Variable | Default (in app) | Description |
|---|---|---|
| `HOST` | `127.0.0.1` | Address the server listens on (set to `0.0.0.0` in the Dockerfile) |
| `PORT` | `5000` | Port the server listens on |
| `APP_ENV` | `development` | Environment name returned by `/info` |
| `APP_VERSION` | `1.0.0` | Version string returned by `/` and `/info` |

---

## The Dockerfile

```dockerfile
FROM python:3.12

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app.py .

ENV HOST=0.0.0.0

EXPOSE 5000

CMD ["python", "app.py"]
```

### Line by line

| Instruction | What it does |
|---|---|
| `FROM python:3.12` | Uses the official Python image as the base |
| `WORKDIR /app` | Sets `/app` as the working directory inside the image |
| `COPY requirements.txt .` | Copies only the dependency list first (see caching below) |
| `RUN pip install -r requirements.txt` | Installs the dependencies at build time |
| `COPY app.py .` | Copies the application code |
| `ENV HOST=0.0.0.0` | Makes the app listen on all interfaces so it is reachable from outside the container |
| `EXPOSE 5000` | Documents the port the app uses |
| `CMD ["python", "app.py"]` | The command that runs when the container starts (exec form) |

---

## How to Run

### Build the image
```bash
sudo docker build -t dockerized-flask-api .
```

### Run a container
```bash
sudo docker run -d -p 5000:5000 --name myapi dockerized-flask-api
```
- `-d` runs the container in the background
- `-p 5000:5000` maps host port 5000 to container port 5000
- `--name myapi` gives the container a readable name

### Test it
```bash
curl localhost:5000
curl localhost:5000/health
curl localhost:5000/info
curl "localhost:5000/add?a=5&b=3"
```

### Run with different settings (no rebuild needed)
```bash
sudo docker run -d -p 5001:5000 \
  -e APP_ENV=production \
  -e APP_VERSION=2.0.0 \
  --name myapi2 dockerized-flask-api

curl localhost:5001/info
```
One image, different configuration — this is how the same image moves between dev, staging and production.

### Clean up
```bash
sudo docker stop myapi myapi2
sudo docker rm myapi myapi2
```

---

## Verifying It Works

| Check | Command | Expected result |
|---|---|---|
| Image exists | `sudo docker images` | `dockerized-flask-api` is listed |
| Container is running | `sudo docker ps` | Status `Up`, ports `0.0.0.0:5000->5000/tcp` |
| Endpoints respond | `curl localhost:5000/health` | JSON with `"status": "ok"` |
| Running inside a container | Compare `/info` hostname with `docker ps` | Hostname equals the container ID |
| ENV is applied | `sudo docker logs myapi` | `Starting app on 0.0.0.0:5000` |

---

## Problems I Faced and How I Solved Them

### 1. `pip install requirements.txt` fails

**Problem:** The first version of the Dockerfile had:
```dockerfile
RUN pip install requirements.txt
```
pip treats `requirements.txt` as the name of a package to install, and no such package exists.

**Solution:** Add the `-r` flag, which tells pip to read the file and install every package listed in it:
```dockerfile
RUN pip install -r requirements.txt
```

---

### 2. `app.py` was never copied into the image

**Problem:** The first Dockerfile only copied `requirements.txt`, so `CMD ["python", "app.py"]` would fail because `app.py` did not exist inside the image.

**Solution:** Add a second `COPY` for the application code.

---

### 3. Wrong instruction order breaks layer caching

**Problem:** `COPY app.py .` was placed before `RUN pip install`. Docker builds images in layers and reuses (caches) a layer only if nothing before it changed. With this order, every small code change invalidated the cache and forced Docker to reinstall all dependencies on every build.

**Solution:** Copy and install dependencies first, then copy the code:
```dockerfile
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY app.py .
```
Now editing `app.py` only rebuilds the last layers, and the pip step shows `CACHED`.

**Rule of thumb:** things that change rarely go at the top, things that change often go at the bottom.

---

### 4. The app runs but is unreachable from the browser

**Problem:** By default the app listens on `127.0.0.1`. Inside a container, that address means "only accept connections from inside this container", so requests coming from the host through the published port never reach the app.

**Solution:** Make the app listen on all interfaces (`0.0.0.0`) using an environment variable instead of changing the code:
```dockerfile
ENV HOST=0.0.0.0
```

---

### 5. Shell form vs. exec form for `CMD`

**Problem:** The first version used the shell form:
```dockerfile
CMD python app.py
```
In shell form the app runs as a child of `/bin/sh`, which does not forward signals. When running `docker stop`, the app never receives `SIGTERM`, so Docker waits 10 seconds and then force-kills it.

**Solution:** Use the exec form, so the app itself is the main process (PID 1) and receives signals directly:
```dockerfile
CMD ["python", "app.py"]
```

---

### 6. `no space left on device` during build

**Problem:** The build failed with:
```
ERROR: failed to build: failed to solve: failed to compute cache key: failed to copy:
... write /var/lib/containerd/io.containerd.content.v1.content/ingest/.../data: no space left on device
```

**Investigation:** `df -h` showed that the VM (Red Hat Enterprise Linux 10) has `/var` on its own small partition, while the root partition had plenty of free space:
```
/dev/nvme0n2p3   20G   5.8G   15G   29%   /
/dev/nvme0n2p6  960M   832M  129M   87%   /var
```
Docker stores images and build data under `/var/lib/docker` and `/var/lib/containerd`. The `python:3.12` base image alone is about 1 GB, larger than the entire `/var` partition, so cleaning up with `docker system prune` would never have been enough.

**Solution:** Move Docker's storage to the root partition and bind-mount it back to the original paths, so Docker keeps using the same paths while the data actually lives on the larger disk.

```bash
# 1. Stop Docker
sudo systemctl stop docker docker.socket containerd

# 2. Move the data to the root partition
sudo mkdir -p /data
sudo mv /var/lib/docker /data/docker
sudo mv /var/lib/containerd /data/containerd
sudo mkdir /var/lib/docker /var/lib/containerd
```

Add these lines to `/etc/fstab` so the bind mounts survive reboots:
```
/data/docker      /var/lib/docker      none  bind  0 0
/data/containerd  /var/lib/containerd  none  bind  0 0
```

```bash
# 3. Apply the mounts and fix SELinux labels (important on RHEL)
sudo systemctl daemon-reload
sudo mount -a
sudo restorecon -R /var/lib/docker /var/lib/containerd

# 4. Start Docker again and verify
sudo systemctl start containerd docker
df -h /var/lib/docker    # should now show the root partition
```

**Lesson:** Always check disk layout (`df -h`) and where a service stores its data before blaming the tool. This is a common real-world issue on servers that use separate partitions.

---

## Next Steps

- [ ] Switch the base image to `python:3.12-slim` and `python:3.12-alpine` and compare image sizes
- [ ] Add `--no-cache-dir` to `pip install` to keep the image smaller
- [ ] Add a `.dockerignore` file (exclude `__pycache__`, `.git`, `venv`)
- [ ] Run the app as a non-root user
- [ ] Add a `HEALTHCHECK` instruction using the `/health` endpoint

### Image size comparison

| Base image | Size |
|---|---|
| `python:3.12` | _fill in_ |
| `python:3.12-slim` | _fill in_ |
| `python:3.12-alpine` | _fill in_ |
