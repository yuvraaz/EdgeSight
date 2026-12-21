# Architecture

EdgeSight is a single process with three runtime pieces:

1. **Configuration** loads YAML camera inventory and resolves RTSP URLs from the environment.
2. **Camera workers** each own one RTSP client, a size-1 latest-frame buffer, and reconnect backoff.
3. **FastAPI** serves `GET /health` from the in-memory camera status.

```text
.env / secrets.env          config/cameras.yaml
        \                       /
         \                     /
          v                   v
        RuntimeConfig (validated, secrets stay in memory)
                       |
                       v
              StreamManager
           /        |        \
   CameraWorker  CameraWorker  ...
     RTSP client   RTSP client
     latest frame  latest frame
           \        |        /
            v       v       v
             FramePipeline (target FPS, sample JPEG)
                       |
                       v
                 GET /health
```

## Module boundaries

| Path | Responsibility |
| --- | --- |
| `src/edgesight/core/` | Settings, logging, redaction, startup/shutdown |
| `src/edgesight/camera/` | Stream interface, RTSP client, workers, frame helpers |
| `src/edgesight/api/` | HTTP application and routes |
| `src/edgesight/device/` | Secret-free health payload |

Hardware-facing capture stays in `camera/rtsp_client.py`. The rest of the application talks to the `CameraClient` protocol, which unit tests replace with fakes.

## Capture and buffering

Each enabled, configured camera runs on its own daemon thread. OpenCV reads are blocking, so they stay off the API event loop.

The worker keeps only the newest valid frame. A slow consumer drops stale frames instead of growing a queue. The pipeline samples that latest frame at `target_fps` and can write one JPEG per camera under `data/samples/`.

## Failure isolation

A disconnect, timeout, or invalid frame affects only that worker. The worker releases the capture, waits with bounded exponential backoff, and tries again. Other cameras and `/health` keep running.

## Shutdown

Stop sets a threading event, joins worker threads, releases OpenCV captures, and clears frame buffers. The FastAPI lifespan hook runs this path on process exit.

## Security notes

- RTSP URLs are resolved from environment variables named in YAML.
- Logs and health payloads redact `rtsp://user:password@...`.
- `.env`, `config/secrets.env`, `config/cameras.yaml`, and `data/` samples are gitignored.
