// Static site for getwonderfall.com. Keeps the addresses GitHub Pages served:
// /privacy.html and /privacy both answer 200, /blog redirects to /blog/.
import VIDEO_SIZES from "../dist/worker/video-sizes.json";

const CANONICAL = "getwonderfall.com";
const TEXT = /^(text\/|application\/(javascript|json|xml)|image\/svg)/;
const PART = 1 << 20; // the build cuts each video into parts of this size

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.hostname === "www." + CANONICAL || url.protocol === "http:") {
      url.protocol = "https:";
      if (url.hostname === "www." + CANONICAL) url.hostname = CANONICAL;
      return Response.redirect(url.toString(), 301);
    }

    const size = VIDEO_SIZES[url.pathname];
    if (size && request.method === "GET" && request.headers.has("range")) {
      const part = await videoRange(request, env, ctx, url, size);
      if (part) return part;
    }

    const response = await page(request, env, url);
    const copy = new Response(response.body, response);
    const type = copy.headers.get("content-type") || "";
    if (TEXT.test(type) && !type.includes("charset")) copy.headers.set("content-type", type + "; charset=utf-8");
    if (size) copy.headers.set("accept-ranges", "bytes");
    return copy;
  },
};

async function page(request, env, url) {
  const asset = (path) => env.ASSETS.fetch(new Request(new URL(path, url.origin), request));
  const path = url.pathname;

  if (path.startsWith("/_video-parts/")) {
    // Internal files, see videoRange.
  } else if (path.endsWith("/")) {
    const index = await asset(path + "index.html");
    if (index.status !== 404) return index;
  } else {
    const file = await asset(path);
    if (file.status !== 404) return file;
    if (!path.split("/").pop().includes(".")) {
      const html = await asset(path + ".html");
      if (html.status !== 404) return html;
      const folder = await env.ASSETS.fetch(new URL(path + "/index.html", url.origin), { method: "HEAD" });
      if (folder.status === 200) return Response.redirect(url.origin + path + "/" + url.search, 301);
    }
  }

  const missing = await env.ASSETS.fetch(new URL("/404.html", url.origin));
  return new Response(request.method === "HEAD" ? null : missing.body, { status: 404, headers: missing.headers });
}

// Workers assets ignore Range, and Safari refuses to play video without it.
// Reading parts instead of the whole file keeps seeking cheap in CPU time.
async function videoRange(request, env, ctx, url, size) {
  const range = /^bytes=(\d*)-(\d*)$/.exec(request.headers.get("range"));
  if (!range || (range[1] === "" && range[2] === "")) return null;
  const start = range[1] === "" ? Math.max(0, size - Number(range[2])) : Number(range[1]);
  const end = range[1] === "" || range[2] === "" ? size - 1 : Math.min(Number(range[2]), size - 1);

  const whole = await env.ASSETS.fetch(new URL(url.pathname, url.origin), { method: "HEAD" });
  const ifRange = request.headers.get("if-range");
  if (whole.status !== 200 || (ifRange && ifRange !== whole.headers.get("etag"))) return null;

  const headers = new Headers(whole.headers);
  headers.delete("content-length");
  headers.set("accept-ranges", "bytes");
  if (start >= size || start > end) {
    headers.set("content-range", `bytes */${size}`);
    return new Response(null, { status: 416, headers });
  }
  headers.set("content-range", `bytes ${start}-${end}/${size}`);

  const { readable, writable } = new FixedLengthStream(end - start + 1);
  const name = url.pathname.split("/").pop();
  const send = async () => {
    for (let i = Math.floor(start / PART); i <= Math.floor(end / PART); i++) {
      const part = await env.ASSETS.fetch(new URL(`/_video-parts/${name}/${i}.bin`, url.origin));
      if (!part.ok) throw new Error(`Missing part ${i} of ${name}`);
      const from = Math.max(0, start - i * PART);
      const to = Math.min(PART, end + 1 - i * PART, size - i * PART);
      if (from === 0 && to === Math.min(PART, size - i * PART)) {
        await part.body.pipeTo(writable, { preventClose: true });
      } else {
        const writer = writable.getWriter();
        await writer.write(new Uint8Array(await part.arrayBuffer(), from, to - from));
        writer.releaseLock();
      }
    }
    await writable.close();
  };
  // A viewer who closes or seeks mid-stream ends up here too; nothing to report.
  ctx.waitUntil(send().catch((error) => writable.abort(error).catch(() => {})));
  return new Response(readable, { status: 206, headers });
}
