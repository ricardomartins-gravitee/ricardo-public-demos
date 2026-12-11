/* Loaded by node before the inspector, through NODE_OPTIONS. The image keeps its own command.
   The playground's agent list is read when a call arrives. With no list, the page is the public one plus the octopus.
   One guest question is the gateway request id it started with. Calls that forward that id stay in it.
   The MCP session setup is not a request. */
const fs = require("node:fs");
const Module = require("node:module");

const DIR = "/opt/agent-inspector-agents";
const AGENTS = process.env.AGENT_INSPECTOR_AGENTS || DIR + "/agents.json";
const MARK = "agent-inspector-agents";

function requestBody(evt) {
  const log = (evt && evt.log) || {};
  return String((log.entrypointRequest || {}).body || (log.endpointRequest || {}).body || "");
}

function headerValue(evt, name) {
  const log = (evt && evt.log) || {};
  const bags = [
    (log.entrypointRequest || {}).headers,
    (log.endpointRequest || {}).headers,
    (log.entrypointResponse || {}).headers,
    (log.endpointResponse || {}).headers,
  ];
  const want = String(name || "").toLowerCase();
  for (const headers of bags) {
    if (!headers) continue;
    for (const key of Object.keys(headers)) {
      if (key.toLowerCase() !== want) continue;
      const value = headers[key];
      if (Array.isArray(value)) return value.join(",");
      return value == null ? "" : String(value);
    }
  }
  return "";
}

function rpcMethods(evt) {
  const body = requestBody(evt).trim();
  if (!body) return [];
  try {
    const parsed = JSON.parse(body);
    const items = Array.isArray(parsed) ? parsed : [parsed];
    return items.map((item) => (item && typeof item.method === "string" ? item.method : "")).filter(Boolean);
  } catch (err) {
    const found = body.match(/"method"\s*:\s*"([^"]+)"/);
    return found ? [found[1]] : [];
  }
}

/* The streamable HTTP session: initialize, the initialized notification, the event-stream GET, and DELETE. */
function mcpEndpoint(uri) {
  const path = String(uri || "").split("?")[0];
  return /\/mcp(?:\/|$)/i.test(path) || /(?:^|\/)[^/]*mcp$/i.test(path);
}

function sessionNoise(evt) {
  if (!evt || typeof evt !== "object") return false;
  const methods = rpcMethods(evt);
  if (methods.length && methods.every((method) => method === "initialize" || method === "notifications/initialized")) return true;
  const http = String(evt.httpMethod || "").toUpperCase();
  const mcp = mcpEndpoint(evt.uri);
  if (http === "GET" && mcp) return true;
  if (http === "GET" && headerValue(evt, "accept").toLowerCase().indexOf("text/event-stream") >= 0 && (mcp || headerValue(evt, "mcp-session-id"))) return true;
  if (http === "DELETE" && (headerValue(evt, "mcp-session-id") || mcp)) return true;
  return false;
}

function detailsOf(entry) {
  const protocol = (entry && entry._classifyParams && entry._classifyParams.protocol) || {};
  return { protocol: protocol, details: protocol.details || {} };
}

function labelOf(entry) {
  if (!entry) return "";
  const found = detailsOf(entry);
  if (entry.protocol === "mcp" && found.details.toolName) return String(found.details.toolName);
  if (entry.protocol === "mcp" && (found.protocol.subtype === "tool-call" || found.details.method === "tools/call")) return "Tool call";
  if (entry.protocol === "llm") return found.details.model ? String(found.details.model) : "Model call";
  return "";
}

function requestLineOf(entry) {
  if (!entry || !entry.uri) return "";
  const http = String(entry.httpMethod || "").toUpperCase();
  const path = String(entry.uri).split("?")[0];
  return (http ? http + " " : "") + path;
}

function callTitle(outermost, innerEvents) {
  const line = requestLineOf(outermost);
  let named = labelOf(outermost);
  const events = innerEvents || [];
  for (let i = 0; !named && i < events.length; i++) named = labelOf(events[i]);
  if (named === "Tool call" || named === "Model call") named = "";
  if (line && named) return line + " · " + named;
  if (line) return line;
  if (named) return named;
  const name = outermost && outermost.apiName;
  if (name && name !== "Complete Flow" && name !== "Blocked Request") return name;
  return "Gateway call";
}

function kindOf(outermost) {
  if (!outermost) return "http";
  const found = detailsOf(outermost);
  if (outermost.protocol === "a2a" && !outermost.standalone) return "agent";
  if (outermost.protocol === "mcp" && (found.protocol.subtype === "tool-call" || found.details.method === "tools/call")) return "tool";
  if (outermost.protocol === "llm") return "model";
  return outermost.protocol || "http";
}

function listedCall(evt, ts) {
  if (!evt || evt.standalone) return null;
  const found = detailsOf(evt);
  const end = evt.timestamp || ts || 0;
  const ms = evt.responseTimeMs || 0;
  const base = { uri: evt.uri || "", start: end - ms, end: end, ms: ms, agent: null, label: "" };
  if (evt.protocol === "a2a") return Object.assign(base, { kind: "agent" });
  if (evt.protocol === "mcp" && (found.protocol.subtype === "tool-call" || found.details.method === "tools/call")) {
    return Object.assign(base, { kind: "tool", label: found.details.toolName || "Tool call" });
  }
  if (evt.protocol === "llm") return Object.assign(base, { kind: "model", label: found.details.model || "Model call" });
  return null;
}

function methodOf(entry) {
  const found = detailsOf(entry);
  if (found.details.method) return found.details.method;
  const raw = entry && entry._classifyParams && entry._classifyParams.evt;
  const methods = raw ? rpcMethods(raw) : [];
  return methods[0] || "";
}

function httpMethodOf(entry) {
  const raw = entry && entry._classifyParams && entry._classifyParams.evt;
  return (raw && raw.httpMethod) || (entry && entry.httpMethod) || "";
}

/* The id of one guest question. The gateway keeps X-Gravitee-Transaction-Id on every call
   the agent forwards, and that id is the guest's own request id. */
function groupId(evt) {
  if (!evt || typeof evt !== "object") return "";
  const header = headerValue(evt, "x-gravitee-transaction-id").trim();
  if (header) return header;
  return String(evt.transactionId || evt.requestId || "");
}

function noiseEntry(entry) {
  if (!entry) return true;
  if (entry.protocol === "a2a" && !entry.standalone) return false;
  if (entry.protocol === "a2a" && entry.standalone) return true;
  const raw = entry._classifyParams && entry._classifyParams.evt;
  if (raw && sessionNoise(raw)) return true;
  const method = methodOf(entry);
  if (method === "initialize" || method === "notifications/initialized" || method === "ping") return true;
  const http = String(httpMethodOf(entry) || "").toUpperCase();
  if ((http === "GET" || http === "DELETE") && mcpEndpoint(entry.uri)) return true;
  return false;
}

function hiddenFlow(outermost, innerEvents) {
  const events = [outermost].concat(innerEvents || []).filter(Boolean);
  if (!events.length) return false;
  return events.every(noiseEntry);
}

function actorOf(entry, agentFor) {
  if (!entry || noiseEntry(entry)) return [];
  const uri = String(entry.uri || "").split("?")[0];
  const line = requestLineOf(entry) || uri;
  const ms = Number(entry.totalMs || entry.responseTimeMs || 0);
  const agent = typeof agentFor === "function" ? agentFor(uri) : null;
  const found = [];
  if (entry.userText) found.push({ role: "human", who: "Guest", what: String(entry.userText), line: line, ms: ms });
  if (agent || (entry.protocol === "a2a" && !entry.standalone)) {
    found.push({ role: "agent", who: (agent && (agent.name || agent.id)) || "Agent", what: line, line: line, ms: ms });
  } else if (entry.protocol === "llm") {
    found.push({ role: "agent", who: labelOf(entry) || "Model", what: line || "Model call", line: line, ms: ms });
  } else if (entry.protocol === "mcp" || mcpEndpoint(uri)) {
    const tool = labelOf(entry);
    found.push({ role: "mcp", who: tool && tool !== "Tool call" ? tool : "MCP", what: line, line: line, ms: ms });
  } else if (line) {
    found.push({ role: "api", who: "API", what: line, line: line, ms: ms });
  }
  return found;
}

function actors(outermost, innerEvents, agentFor) {
  const events = [];
  if (outermost) events.push(outermost);
  (innerEvents || []).forEach((entry) => {
    if (entry && entry !== outermost) events.push(entry);
  });
  const seen = new Set();
  const list = [];
  events.forEach((entry) => {
    actorOf(entry, agentFor).forEach((actor) => {
      const key = actor.role + "\n" + actor.who + "\n" + actor.what;
      if (seen.has(key)) return;
      seen.add(key);
      list.push(actor);
    });
  });
  return list;
}

const inspector = {
  sessionNoise: sessionNoise,
  callTitle: callTitle,
  kind: kindOf,
  listedCall: listedCall,
  methodOf: methodOf,
  httpMethodOf: httpMethodOf,
  hidden: hiddenFlow,
  groupId: groupId,
  actors: actors,
};
global.__agentInspector = inspector;

function listedBody() {
  return [
    "function listedAgents() {",
    "  try {",
    "    const raw = JSON.parse(fs.readFileSync(process.env.AGENT_INSPECTOR_AGENTS || " + JSON.stringify(AGENTS) + ", 'utf8'));",
    "    const agents = Array.isArray(raw) ? raw : Array.isArray(raw.agents) ? raw.agents : [];",
    "    return agents.filter((agent) => agent && typeof agent.match === 'string' && agent.match);",
    "  } catch (err) {",
    "    return [];",
    "  }",
    "}",
  ].join("\n");
}

function patchServer(source) {
  if (source.includes(MARK)) return source;
  const user = "      const userText = outermost.userText || 'User request to agent';";
  const hook = "function isNoise(evt) {";
  const noise = [
    "function isNoise(evt) {",
    "  const method = (evt.httpMethod || '').toUpperCase();",
    "  if (method === 'OPTIONS' || method === 'HEAD' || method === 'CONNECT') return true;",
    "  if (evt.status === 499) return true;",
    "  return false;",
    "}",
  ].join("\n");
  const broadcast = "    ws.broadcast({\n      type:      'live-steps',\n      apiName:   flowName,";
  if (!source.includes(user) || !source.includes(noise) || !source.includes(broadcast)) {
    console.error("[agent-inspector-agents] the inspector server has moved; names stay off");
    return source;
  }
  source = source.replace(user, [
    "      const speaker = agentOf(outermost && outermost.uri);",
    "      const guestText = (outermost && outermost.userText) || '';",
    "      const userText = guestText || (speaker && speaker.name) || global.__agentInspector.callTitle(outermost, innerEvents);",
  ].join("\n"));
  const innerSteps = "    for (const evt of innerEvents) {\n      allSteps.push(...evt.steps);\n    }";
  if (source.includes(innerSteps)) {
    source = source.replace(innerSteps, [
      innerSteps,
      "    if (outermost && outermost.protocol && outermost.protocol !== 'a2a') {",
      "      allSteps.push(...classifyAtFlush(outermost));",
      "    }",
    ].join("\n"));
  }
  const cached = "    res.setHeader('Content-Type', MIME[ext] || 'application/octet-stream');\n    res.end(data);";
  if (source.includes(cached)) {
    source = source.replace(cached, "    res.setHeader('Content-Type', MIME[ext] || 'application/octet-stream');\n    res.setHeader('Cache-Control', 'no-store');\n    res.end(data);");
  }
  source = source.replace(noise, [
    "function isNoise(evt) {",
    "  const method = (evt.httpMethod || '').toUpperCase();",
    "  if (method === 'OPTIONS' || method === 'HEAD' || method === 'CONNECT') return true;",
    "  if (evt.status === 499) return true;",
    "  if (global.__agentInspector.sessionNoise(evt)) return true;",
    "  return false;",
    "}",
  ].join("\n"));
  const grouped = "    transactionId: evt.transactionId || evt.requestId,";
  if (source.includes(grouped)) {
    source = source.replace(grouped, "    transactionId: global.__agentInspector.groupId(evt),");
  }
  source = source.replace(hook, [
    "/* " + MARK + " */",
    listedBody(),
    "function agentOf(uri) {",
    "  const value = String(uri || '');",
    "  for (const agent of listedAgents()) {",
    "    if (value.includes(agent.match)) return agent;",
    "  }",
    "  return null;",
    "}",
    "function agentsIn(uris) {",
    "  const found = [];",
    "  const seen = new Set();",
    "  for (const uri of uris) {",
    "    const agent = agentOf(uri);",
    "    const key = agent && (agent.id || agent.match);",
    "    if (agent && !seen.has(key)) { seen.add(key); found.push(agent); }",
    "  }",
    "  return found;",
    "}",
    hook,
  ].join("\n"));
  console.log("[agent-inspector-agents] inspector server patched");
  return source.replace(broadcast, [
    "    const agentUris = [outermost && outermost.uri].concat(innerEvents.map((evt) => evt && evt.uri));",
    "    const agents = agentsIn(agentUris);",
    "    const speakerNow = agentOf(outermost && outermost.uri);",
    "    const agent = speakerNow || agents[0] || null;",
    "    const guestTextNow = (outermost && outermost.userText) || '';",
    "    const dur = (outermost && (outermost.totalMs || outermost.responseTimeMs)) || 0;",
    "    const span = {",
    "      start: ts - dur,",
    "      end: ts,",
    "      ms: dur,",
    "      uri: (outermost && outermost.uri) || '',",
    "    };",
    "    const calls = innerEvents.map((evt) => {",
    "      const call = evt && evt !== outermost ? global.__agentInspector.listedCall(evt, ts) : null;",
    "      if (call && call.kind === 'agent') call.agent = agentOf(evt.uri);",
    "      return call;",
    "    }).filter(Boolean);",
    "    if (global.__agentInspector.hidden(outermost, innerEvents)) return;",
    "    const groupId = (outermost && outermost.transactionId) || (innerEvents[0] && innerEvents[0].transactionId) || '';",
    "    const requestId = (outermost && outermost.requestId) || groupId;",
    "    const who = global.__agentInspector.actors(outermost, innerEvents, agentOf);",
    "    ws.broadcast({",
    "      type:      'live-steps',",
    "      groupId,",
    "      requestId,",
    "      who,",
    "      apiName:   flowName,",
    "      agent,",
    "      agents,",
    "      span,",
    "      calls,",
    "      guest: Boolean(guestTextNow),",
    "      kind: (speakerNow || (outermost && outermost.protocol === 'a2a' && !outermost.standalone)) ? 'agent' : global.__agentInspector.kind(outermost),",
    "      title: guestTextNow || (speakerNow && speakerNow.name) || global.__agentInspector.callTitle(outermost, innerEvents),",
    "      method: global.__agentInspector.methodOf(outermost),",
    "      httpMethod: global.__agentInspector.httpMethodOf(outermost),",
  ].join("\n"));
}

function patchApp(source) {
  if (source.includes(MARK)) return source;
  const summary = "      userText, totalTime, status, phases,";
  const status = '<span class="flow-status ${statusClass}"></span>';
  const drawn = "    stepsEl.appendChild(wrapper);";
  if (!source.includes(summary) || !source.includes(status) || !source.includes(drawn)) {
    console.error("[agent-inspector-agents] the inspector page has moved; names stay off");
    return source;
  }
  source = source.replace(summary, "      userText: userText === 'User request to agent' && msg.title ? msg.title : userText, totalTime, status, phases,\n      agent: msg.agent || null,\n      agents: msg.agents || [],\n      span: msg.span || null,\n      calls: msg.calls || [],\n      guest: msg.guest === true,\n      kind: msg.kind || '',\n      title: msg.title || '',\n      method: msg.method || '',\n      httpMethod: msg.httpMethod || '',\n      hidden: msg.hidden === true,\n      groupId: msg.groupId || '',\n      requestId: msg.requestId || '',\n      who: Array.isArray(msg.who) ? msg.who : [],");
  const badges = status + "\n      ${(summary.agents && summary.agents.length ? summary.agents : (summary.agent ? [summary.agent] : [])).map((agent) => `<span class=\"flow-agent\" style=\"color:${agent.color || 'inherit'}\">${agent.icon ? `<i class=\"ph ${agent.icon}\"></i>` : ''}${escapeHtml(agent.name || agent.id || '')}</span>`).join('')}";
  source = source.replace(status, badges);
  const shown = "    currentGroup = null;\n\n    eventCountEl.textContent = liveCount;";
  if (!source.includes(shown)) {
    console.error("[agent-inspector-agents] the inspector page has moved; names stay off");
    return source;
  }
  return source.replace(shown, "    currentGroup = null;\n    if (summary.agent && window.decorateFlowAgent) window.decorateFlowAgent(wrapper, summary.agent);\n    if (window.groupByRequest) window.groupByRequest(wrapper, summary);\n    /* " + MARK + " */\n\n    eventCountEl.textContent = liveCount;");
}

/* A nested agent call forwards the guest's request id. It must not flush that request on its own. */
function patchBuffer(source) {
  if (source.includes(MARK + "-buffer")) return source;
  const root = "    if (entry.isOutermost || entry.requestId === txId) {";
  if (!source.includes(root)) {
    console.error("[agent-inspector-agents] the transaction buffer has moved; requests stay split");
    return source;
  }
  return source.replace(root, "    /* " + MARK + "-buffer */\n    if (entry.requestId === txId) {");
}

function patchHtml(source) {
  if (!source.includes("octopus-smile.svg")) {
    const title = "<h1>AI Agent Inspector</h1>";
    if (source.includes(title)) {
      source = source.replace(title, '<img class="logo" src="assets/octopus-smile.svg" alt="" height="22"/>\n      ' + title);
    }
  }
  if (!source.includes('src="agents.js"') && source.includes('<script src="app.js"></script>')) {
    source = source.replace('<script src="app.js"></script>', '<script src="agents.js"></script>\n  <script src="app.js"></script>');
    const style = '<style>.flow-agent{display:inline-flex;align-items:center;gap:.25rem;font-weight:600}.flow-agent-mark{display:flex;align-items:center;gap:.25rem;font-size:12px;font-weight:600;margin-bottom:.25rem}</style>';
    source = source.replace("</head>", style + "\n</head>");
  }
  if (!source.includes(".who-list")) {
    const who = "<style>.who-list{display:flex;flex-direction:column;padding:4px 0 8px}.who{display:grid;grid-template-columns:4.5rem minmax(0,9rem) minmax(0,1fr) auto;gap:8px;align-items:baseline;padding:6px 2px;border-top:1px solid var(--border)}.who-role{font-size:11px;font-weight:700;letter-spacing:.04em;text-transform:uppercase}.who-human .who-role{color:#c2410c}.who-agent .who-role{color:#1d4ed8}.who-mcp .who-role{color:#0f766e}.who-api .who-role{color:#475569}.who-name,.who-what{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.who-time{font-size:12px;color:var(--text-2)}</style>";
    source = source.replace("</head>", who + "\n</head>");
  }
  return source;
}

function listedAgentsSource() {
  let agents = [];
  try {
    const raw = JSON.parse(fs.readFileSync(AGENTS, "utf8"));
    agents = Array.isArray(raw) ? raw : Array.isArray(raw.agents) ? raw.agents : [];
  } catch (err) {
    agents = [];
  }
  const listed = agents.filter((agent) => agent && typeof agent.match === "string" && agent.match);
  return "window.AGENT_INSPECTOR_AGENTS = " + JSON.stringify(listed) + ";\n";
}

const compile = Module.prototype._compile;
Module.prototype._compile = function (content, filename) {
  const name = String(filename);
  if (name.endsWith("/server.js")) content = patchServer(String(content));
  else if (name.endsWith("/transaction-buffer.js")) content = patchBuffer(String(content));
  return compile.call(this, content, filename);
};

const loadJs = Module._extensions[".js"];
Module._extensions[".js"] = function (module, filename) {
  if (String(filename).endsWith("/server.js")) {
    module._compile(fs.readFileSync(filename, "utf8"), filename);
    return;
  }
  return loadJs.call(this, module, filename);
};

const readFile = fs.readFile;
fs.readFile = function (file, options, callback) {
  if (typeof options === "function") {
    callback = options;
    options = undefined;
  }
  const name = String(file);
  let target = file;
  if (name.endsWith("/agents.js")) target = DIR + "/decorate.js";
  else if (name.endsWith("/octopus-smile.svg")) target = DIR + "/octopus-smile.svg";
  return readFile.call(fs, target, options, function (err, data) {
    if (!err && (name.endsWith("/app.js") || name.endsWith("/index.html") || name.endsWith("/agents.js"))) {
      let text = Buffer.isBuffer(data) ? data.toString("utf8") : String(data);
      if (name.endsWith("/app.js")) text = patchApp(text);
      else if (name.endsWith("/index.html")) text = patchHtml(text);
      else if (!text.includes("window.AGENT_INSPECTOR_AGENTS")) text = listedAgentsSource() + text;
      data = Buffer.isBuffer(data) ? Buffer.from(text) : text;
    }
    callback(err, data);
  });
};

module.exports = inspector;
module.exports.patchServer = patchServer;
module.exports.patchApp = patchApp;
module.exports.patchBuffer = patchBuffer;
