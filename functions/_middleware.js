// Link previews for shared sessions.
// A shared link looks like https://in-ex-now.pages.dev/?s=VIDEO_ID. Messages and
// other apps read the page's og: tags to draw the preview, and they don't run
// the page's script, so this swaps in the session's title and YouTube
// thumbnail before the page goes out. Anything unexpected sends the page as is.
// _routes.json limits this to "/", so catalog.json and images never come here.

const LEVELS = { beginner: "Beginner", intermediate: "Intermediate", experienced: "Experienced" };

// same as cleanTitle() in index.html
function cleanTitle(v, ch) {
  const names = ch ? [ch.name, ch.short] : [];
  if (v.ch === "bharti") names.push("Bharti");
  let t = v.title;
  if (v.ch === "sandy") t = t.replace(/\s+I\s+(?=[A-Z0-9(])/g, " | ");
  names.filter(Boolean).forEach(n => {
    const e = n.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    t = t.replace(new RegExp("\\s+(?:with|by)\\s+" + e + "(?=\\s*(?:\\||$))", "gi"), "");
  });
  const low = names.filter(Boolean).map(n => n.toLowerCase());
  const parts = t.split(/\s*\|\s*/).map(s => s.trim()).filter(s => s && !low.includes(s.toLowerCase()));
  return parts.join(" · ") || v.title;
}

function setContent(value) {
  return { element(e) { e.setAttribute("content", value); } };
}

export async function onRequest({ request, next, env }) {
  const res = await next();
  try {
    const url = new URL(request.url);
    const id = url.searchParams.get("s");
    if (!id || !/^[A-Za-z0-9_-]{11}$/.test(id)) return res;
    if (!res.ok || !(res.headers.get("content-type") || "").includes("text/html")) return res;

    const catRes = await env.ASSETS.fetch(new URL("/catalog.json", url.origin));
    if (!catRes.ok) return res;
    const cat = await catRes.json();
    const v = (cat.videos || []).find(x => x.id === id);
    if (!v) return res;
    const ch = (cat.channels || []).find(c => c.id === v.ch);

    const title = cleanTitle(v, ch);
    const mins = (v.approx ? "about " : "") + Math.max(1, Math.round(v.sec / 60)) + " min";
    const desc = [ch ? ch.name : "", mins, LEVELS[v.level] || ""].filter(Boolean).join(" · ") +
      ". A guided breathwork session on In · Ex · Now.";
    const link = url.origin + "/?s=" + id;
    const image = "https://i.ytimg.com/vi/" + id + "/hqdefault.jpg";

    const out = new HTMLRewriter()
      .on("title", { element(e) { e.setInnerContent(title + " · In · Ex · Now"); } })
      .on('meta[name="description"]', setContent(desc))
      .on('meta[property="og:title"]', setContent(title))
      .on('meta[property="og:description"]', setContent(desc))
      .on('meta[property="og:url"]', setContent(link))
      .on('meta[property="og:image"]', setContent(image))
      .on('meta[property="og:image:width"]', setContent("480"))
      .on('meta[property="og:image:height"]', setContent("360"))
      .on('meta[property="og:image:alt"]', setContent(title))
      .on('meta[name="twitter:title"]', setContent(title))
      .on('meta[name="twitter:description"]', setContent(desc))
      .on('meta[name="twitter:image"]', setContent(image))
      .transform(res);
    // previews differ by ?s=, so no cache should hand one session's tags to another
    const headers = new Headers(out.headers);
    headers.set("Cache-Control", "no-cache");
    headers.delete("ETag");
    headers.delete("Content-Length");
    return new Response(out.body, { status: out.status, headers });
  } catch (e) {
    return res;
  }
}
