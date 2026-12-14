import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { setImmediate } from "node:timers/promises";
import { test } from "node:test";

// A DOM boundary for exercising the page through its click handlers, using fixed
// rectangles to make the direction and endpoints of the SVG arrows observable.
class Element {
  children = [];
  dataset = {};
  style = {};
  attributes = new Map();
  listeners = new Map();
  className = "";
  hidden = false;
  open = false;
  text = "";

  constructor(tag) { this.tag = tag; }

  classList = {
    contains: (name) => this.className.split(" ").includes(name),
    add: (name) => { if (!this.classList.contains(name)) this.className += " " + name; },
    remove: (name) => { this.className = this.className.split(" ").filter((part) => part !== name).join(" "); },
    toggle: (name, on) => { if (on) this.classList.add(name); else this.classList.remove(name); },
  };

  set textContent(text) { this.text = String(text); this.replaceChildren(); }
  get textContent() { return this.text + this.children.map((item) => item.textContent).join(""); }
  setAttribute(name, value) { this.attributes.set(name, String(value)); }
  getAttribute(name) { return this.attributes.get(name); }
  addEventListener(name, handler) { this.listeners.set(name, handler); }
  dispatch(name) { this.listeners.get(name)?.({ target: this }); }
  showModal() { assert.equal(this.open, false); this.open = true; }
  close() { this.open = false; }

  append(...nodes) {
    for (const node of nodes) {
      node.remove();
      node.parent = this;
      this.children.push(node);
    }
  }

  replaceChildren() { for (const node of [...this.children]) node.remove(); }
  remove() {
    if (!this.parent) return;
    this.parent.children.splice(this.parent.children.indexOf(this), 1);
    this.parent = null;
  }

  matches(selector) {
    if (selector.startsWith("#")) return this.getAttribute("id") === selector.slice(1);
    if (selector.startsWith(".")) return this.classList.contains(selector.slice(1));
    if (selector === '[data-kind="gravitee"][data-phase="request"] span') {
      return this.tag === "span" && this.parent.dataset.kind === "gravitee" && this.parent.dataset.phase === "request";
    }
    return this.tag === selector;
  }

  querySelectorAll(selectors) {
    const result = [];
    const wanted = selectors.split(",").map((part) => part.trim());
    for (const node of this.children) {
      if (wanted.some((selector) => node.matches(selector))) result.push(node);
      result.push(...node.querySelectorAll(selectors));
    }
    return result;
  }

  querySelector(selector) { return this.querySelectorAll(selector)[0]; }

  getBoundingClientRect() {
    const card = this.classList.contains("card");
    const left = card ? Number(this.style.gridColumn) * 150 : 0;
    const top = card ? Number(this.style.gridRow) * 90 : 0;
    return { left, right: left + 100, top, bottom: top + 40, width: 100, height: 40 };
  }
}

async function page(context, respond) {
  const document = new Element("document");
  const html = await readFile(new URL("../../index.html", import.meta.url), "utf8");
  for (const [, tag, id] of html.matchAll(/<(\w+)[^>]*\bid="([^"]+)"/g)) {
    const element = new Element(tag);
    element.setAttribute("id", id);
    document.append(element);
  }
  const get = (id) => document.querySelector("#" + id);
  get("draw").disabled = true;
  get("slow").checked = true;
  get("network").hidden = true;
  get("history").hidden = true;
  document.createElement = (tag) => new Element(tag);
  document.createElementNS = (_, tag) => new Element(tag);
  document.createTextNode = (text) => Object.assign(new Element("#text"), { text });

  const timeouts = [];
  const observers = [];
  context.mock.method(globalThis, "fetch", async (path, options) => ({ json: async () => respond(path, options) }));
  context.mock.method(globalThis, "setTimeout", (callback) => timeouts.push(callback));
  Object.assign(globalThis, {
    document,
    requestAnimationFrame: (callback) => callback(),
    ResizeObserver: class {
      constructor(callback) { observers.push(callback); }
      observe() { /* Fixed rectangles already include all observed elements. */ }
      disconnect() { /* The test owns the callbacks. */ }
    },
  });
  context.after(() => {
    delete globalThis.document;
    delete globalThis.requestAnimationFrame;
    delete globalThis.ResizeObserver;
  });

  async function advance() {
    assert.ok(timeouts.length, "an animation transition is pending");
    timeouts.shift()();
    await setImmediate();
  }
  return { get, advance, observers };
}

const catalog = [
  { id: "keyed", name: "Find services", method: "GET", needsKey: true, panel: "Access" },
  { id: "direct", name: "Read inventory", method: "GET" },
];
const request = { method: "GET", url: "http://localhost:8155/v1/services", headers: { Accept: "application/json" } };
const gatewayCall = {
  request,
  status: 200,
  elapsed: 43,
  body: '{"count":1}',
  responseHeaders: { "X-Gravitee-Request-Id": "request-01" },
  trace: { participants: ["client", "gravitee", "api"], apiAnswered: true },
};

test("Call Stage animates gateway and direct calls, shows responses and replays history", async (context) => {
  const posts = [];
  const lookups = [];
  const { get, advance, observers } = await page(context, (path, options) => {
    if (path === "/api/calls") return { title: "Services", calls: catalog.map((call) => ({ ...call })) };
    if (path.startsWith("/api/gravitee?")) {
      lookups.push(Object.fromEntries(new URL(path, request.url).searchParams));
      return { log: { plan: "Sandbox", application: "Consumer", gatewayMs: 12 } };
    }
    posts.push({ path, body: JSON.parse(options.body) });
    if (path === "/api/calls/keyed") return structuredClone(gatewayCall);
    assert.equal(path, "/api/calls/direct");
    return { ...gatewayCall, status: 503, body: "Unavailable", trace: { participants: ["client", "api"] }, responseHeaders: {} };
  });
  await import("../../app.js");
  assert.equal(get("title").textContent, "Services");
  assert.equal(get("draw").disabled, true);
  get("network-toggle").dispatch("click");
  assert.match(get("network-detail").textContent, /after you press Call/);

  const [keyed, direct] = get("tabs").children;
  keyed.dispatch("click");
  assert.equal(get("draw").disabled, false);
  assert.equal(get("panel-body").querySelector("input").getAttribute("aria-label"), "Key for Find services");
  get("panel-body").querySelector("input").value = "entered";
  get("draw").dispatch("click");
  await setImmediate();

  const stage = () => get("sequence").querySelector(".stage");
  const flight = () => stage().querySelector(".flight");
  const arrows = () => stage().querySelectorAll("line");
  assert.deepEqual(posts, [{ path: "/api/calls/keyed", body: { key: "entered" } }]);
  assert.deepEqual(lookups, [{ requestId: "request-01", path: "/v1/services" }]);
  assert.match(get("network-detail").textContent, /Sandbox.*Consumer/s);
  assert.equal(arrows().length, 0, "the animation starts at the client");
  assert.equal(stage().querySelectorAll(".held").length, 5);

  await advance();
  assert.match(flight().textContent, /RequestGET\/v1\/services/);
  assert.equal(arrows()[0].getAttribute("x1"), "250");
  assert.equal(arrows()[0].getAttribute("x2"), "300");
  arrows()[0].dispatch("transitionend");
  assert.equal(arrows()[0].getAttribute("marker-end"), "url(#to-box)");
  await advance();
  assert.equal(arrows().length, 2);
  await advance();
  assert.match(flight().textContent, /Response2001 service/);
  assert.equal(flight().classList.contains("down"), true);
  assert.equal(arrows()[2].getAttribute("x1"), arrows()[2].getAttribute("x2"));
  assert.equal(flight().style.top, "155px");
  await advance();
  assert.equal(flight().classList.contains("down"), false);
  assert.equal(arrows()[3].getAttribute("x1"), "450");
  assert.equal(arrows()[3].getAttribute("x2"), "400");
  await advance();
  await advance();
  assert.equal(flight().classList.contains("leaving"), true);
  await advance();
  assert.equal(flight(), undefined);
  assert.equal(stage().querySelectorAll(".held").length, 0);
  assert.equal(get("live-label").textContent, "Find services · 200");
  assert.equal(keyed.querySelector(".tab-status").textContent, "200");
  observers.at(-1)();

  const [gatewayRequest, gatewayResponse] = stage().querySelectorAll(".card").filter((card) => card.dataset.kind === "gravitee");
  gatewayRequest.dispatch("click");
  assert.equal(get("modal").open, true);
  assert.equal(get("modal-title").textContent, "Gravitee · request");
  assert.match(get("modal-body").textContent, /Gravitee forwarded the call.*Sandbox.*"count": 1/s);
  get("modal-close").dispatch("click");
  gatewayResponse.dispatch("click");
  assert.equal(get("modal-title").textContent, "Gravitee · response");
  get("modal").dispatch("click");
  assert.equal(get("modal").open, false);

  direct.dispatch("click");
  get("slow").checked = false;
  get("draw").dispatch("click");
  await setImmediate();
  assert.equal(arrows().length, 3, "fast mode shows the complete route first");
  assert.match(flight().textContent, /RequestGET/);
  await advance();
  assert.match(flight().textContent, /Response503Unavailable/);
  await advance();
  await advance();
  assert.equal(get("live-label").textContent, "Read inventory · 503");
  assert.equal(lookups.length, 1, "a direct call has no gateway log");
  assert.equal(get("network-rows").children.length, 2);
  assert.equal(direct.querySelector(".tab-status").classList.contains("err"), true);

  get("history-toggle").dispatch("click");
  assert.equal(get("history").hidden, false);
  get("history-list").children[1].dispatch("click");
  assert.equal(get("history").hidden, true);
  assert.equal(get("live-label").textContent, "Find services · 200");
  assert.equal(arrows().length, 5);
  assert.equal(posts.length, 2, "replay does not send another request");
  assert.equal(lookups.length, 1, "replay does not request the gateway log again");
});
