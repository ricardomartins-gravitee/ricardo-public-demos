/* Loaded by node before the inspector, through NODE_OPTIONS. The image keeps its own command.
   The playground's agent list is read when a call arrives. With no list, the page is the public one plus the octopus. */
const fs = require("node:fs");
const Module = require("node:module");

const DIR = "/opt/agent-inspector-agents";
const AGENTS = process.env.AGENT_INSPECTOR_AGENTS || DIR + "/agents.json";
const MARK = "agent-inspector-agents";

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
  const broadcast = "    ws.broadcast({\n      type:      'live-steps',\n      apiName:   flowName,";
  if (!source.includes(user) || !source.includes(hook) || !source.includes(broadcast)) {
    console.error("[agent-inspector-agents] the inspector server has moved; names stay off");
    return source;
  }
  source = source.replace(user, [
    "      const speaker = agentOf(outermost && outermost.uri);",
    "      const userText = outermost.userText || (speaker && speaker.name) || 'User request to agent';",
  ].join("\n"));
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
  return source.replace(broadcast, [
    "    const agentUris = [outermost && outermost.uri].concat(innerEvents.map((evt) => evt && evt.uri));",
    "    const agents = agentsIn(agentUris);",
    "    const agent = agentOf(outermost && outermost.uri) || agents[0] || null;",
    "    const span = {",
    "      start: ts - ((outermost && outermost.totalMs) || 0),",
    "      end: ts,",
    "      ms: (outermost && outermost.totalMs) || 0,",
    "      uri: (outermost && outermost.uri) || '',",
    "    };",
    "    const calls = innerEvents.filter((evt) => evt && evt.protocol === 'a2a' && !evt.standalone && evt !== outermost).map((evt) => ({",
    "      uri: evt.uri || '',",
    "      start: (evt.timestamp || ts) - (evt.responseTimeMs || 0),",
    "      end: evt.timestamp || ts,",
    "      ms: evt.responseTimeMs || 0,",
    "      agent: agentOf(evt.uri),",
    "    }));",
    "    ws.broadcast({",
    "      type:      'live-steps',",
    "      apiName:   flowName,",
    "      agent,",
    "      agents,",
    "      span,",
    "      calls,",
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
  source = source.replace(summary, summary + "\n      agent: msg.agent || null,\n      agents: msg.agents || [],\n      span: msg.span || null,\n      calls: msg.calls || [],");
  const badges = status + "\n      ${(summary.agents && summary.agents.length ? summary.agents : (summary.agent ? [summary.agent] : [])).map((agent) => `<span class=\"flow-agent\" style=\"color:${agent.color || 'inherit'}\">${agent.icon ? `<i class=\"ph ${agent.icon}\"></i>` : ''}${escapeHtml(agent.name || agent.id || '')}</span>`).join('')}";
  source = source.replace(status, badges);
  return source.replace(drawn, drawn + "\n    if (summary.agent && window.decorateFlowAgent) window.decorateFlowAgent(wrapper, summary.agent);\n    if (window.nestAgentCalls) window.nestAgentCalls(wrapper, summary);\n    /* " + MARK + " */");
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
  if (!source.includes(".agent-timeline")) {
    const timeline = '<style>.agent-timeline{display:flex;flex-direction:column;gap:6px;padding:10px 12px 2px}.tl-row{display:grid;grid-template-columns:132px 1fr;gap:8px;align-items:center}.tl-name{display:flex;align-items:center;gap:.3rem;font-size:12px;font-weight:600;overflow:hidden;white-space:nowrap}.tl-track{position:relative;height:18px;border-radius:999px;background:var(--bg);border:1px solid var(--border)}.tl-bar{position:absolute;top:2px;height:12px;border-radius:999px;min-width:4px}.tl-bar.is-child{cursor:pointer}.flow-called{font-size:12px;color:var(--text-2)}.agent-nested{padding:0 8px 8px}.flow-nested{margin:6px 4px;border:1px solid var(--border);border-radius:8px}</style>';
    source = source.replace("</head>", timeline + "\n</head>");
  }
  return source;
}

const compile = Module.prototype._compile;
Module.prototype._compile = function (content, filename) {
  if (String(filename).endsWith("/server.js")) content = patchServer(content);
  return compile.call(this, content, filename);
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
    if (!err && (name.endsWith("/app.js") || name.endsWith("/index.html"))) {
      const text = Buffer.isBuffer(data) ? data.toString("utf8") : String(data);
      const next = name.endsWith("/app.js") ? patchApp(text) : patchHtml(text);
      data = Buffer.isBuffer(data) ? Buffer.from(next) : next;
    }
    callback(err, data);
  });
};
