export function connectMobileFrames(screen: HTMLImageElement, path: string, failed: (error: Error) => void): () => void {
  const url = new URL(path, location.href);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  let socket: WebSocket;
  let retry = 0;
  let closed = false;
  let drawing = false;
  let pending: Blob | undefined;
  let displayed: string | undefined;

  async function draw() {
    drawing = true;
    try {
      while (pending && !closed) {
        const previous = displayed;
        displayed = URL.createObjectURL(pending);
        pending = undefined;
        screen.src = displayed;
        try {
          await screen.decode();
        } finally {
          if (previous) URL.revokeObjectURL(previous);
        }
      }
    } catch {
      if (!closed) failed(new Error("Das mobile Bild konnte nicht angezeigt werden."));
    } finally {
      drawing = false;
    }
  }

  function connect() {
    socket = new WebSocket(url);
    socket.onmessage = ({ data }: MessageEvent<unknown>) => {
      if (closed || !(data instanceof Blob)) return;
      pending = data.slice(0, data.size, "image/jpeg");
      if (!drawing) void draw();
    };
    socket.onclose = ({ code }) => {
      if (closed) return;
      if (code === 1013) retry = window.setTimeout(connect, 750);
      else failed(new Error("Die Bildverbindung zur mobilen Vorschau wurde beendet."));
    };
  }

  connect();
  return () => {
    closed = true;
    window.clearTimeout(retry);
    socket.close();
    if (displayed) URL.revokeObjectURL(displayed);
  };
}
