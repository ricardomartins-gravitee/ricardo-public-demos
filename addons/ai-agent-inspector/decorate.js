/* Names an agent lane. A gateway call made while an agent request is open is placed inside that agent
   as its own step: the request path and the time already on the row. A bar chart of those calls is all
   dots when every duration is 0, so it is not drawn. A new question from the guest is its own row. */
(function () {
  var SLACK_MS = 400;
  var turn = null;

  function list() {
    return document.getElementById("stepsContainer");
  }

  function agentName(agent, fallback) {
    return (agent && (agent.name || agent.id)) || fallback || "Agent";
  }

  function inside(childStart, childEnd, parentStart, parentEnd) {
    var child = childEnd - childStart;
    var parent = parentEnd - parentStart;
    return childStart >= parentStart - SLACK_MS && childEnd <= parentEnd + SLACK_MS && child < parent;
  }

  function isAgent(wrapper) {
    if (!wrapper) return false;
    if (wrapper._kind && wrapper._kind !== "agent") return false;
    return !!(wrapper._agent && (wrapper._agent.id || wrapper._agent.match || wrapper._agent.name));
  }

  function sameAgent(a, b) {
    var left = a && a._agent;
    var right = b && b._agent;
    if (!left || !right) return false;
    if (left.id && right.id && left.id === right.id) return true;
    if (left.match && right.match && left.match === right.match) return true;
    if (left.name && right.name && left.name === right.name) return true;
    if (left.id && (left.id === right.match || left.id === right.name)) return true;
    if (right.id && (right.id === left.match || right.id === left.name)) return true;
    return false;
  }

  function lineText(node) {
    return String((node && node.textContent) || "").replace(/\s+/g, " ").trim();
  }

  function requestOf(wrapper) {
    var nodes = wrapper.querySelectorAll(".arrow-label");
    for (var i = 0; i < nodes.length; i++) {
      var found = lineText(nodes[i]).match(/^(GET|POST|PUT|DELETE|PATCH)\s+(\S+)/i);
      if (found) return { http: found[1].toUpperCase(), uri: found[2].split("?")[0] };
    }
    return { http: "", uri: "" };
  }

  function agentFromUri(uri) {
    var agents = window.AGENT_INSPECTOR_AGENTS || [];
    var value = String(uri || "");
    for (var i = 0; i < agents.length; i++) {
      var agent = agents[i];
      if (agent && agent.match && value.indexOf(agent.match) >= 0) return agent;
    }
    return null;
  }

  function dividerTitle(wrapper) {
    var nodes = wrapper.querySelectorAll(".divider-label");
    for (var i = 0; i < nodes.length; i++) {
      var text = lineText(nodes[i]);
      var tool = text.match(/Tool Call\s+[—–-]\s+(.+)/);
      if (tool && tool[1] && tool[1] !== "unknown") return tool[1];
      if (/^LLM\b/.test(text) || /^MCP\b/.test(text)) return text;
    }
    return "";
  }

  function pathOf(request) {
    return String((request && request.uri) || "").split("?")[0];
  }

  function agentCard(wrapper, summary, request) {
    var tags = (summary && summary.tags) || [];
    if (tags.indexOf("agent-card") >= 0) return true;
    var uris = [pathOf(request), String(wrapper.dataset.uri || "").split("?")[0]];
    var nodes = wrapper.querySelectorAll(".arrow-label");
    for (var i = 0; i < nodes.length; i++) uris.push(lineText(nodes[i]));
    for (var j = 0; j < uris.length; j++) {
      if (/agent-card\.json|\.well-known\/agent-card/i.test(uris[j] || "")) return true;
    }
    return false;
  }

  function dropped(wrapper, summary, request) {
    if (summary.hidden) return true;
    if (agentCard(wrapper, summary, request)) return true;
    var method = summary.method || "";
    var dividers = wrapper.querySelectorAll(".divider-label");
    for (var i = 0; i < dividers.length; i++) {
      var text = lineText(dividers[i]);
      if (text === "MCP — initialize" || text === "MCP — notifications/initialized") return true;
    }
    if (method === "initialize" || method === "notifications/initialized") return true;
    var http = String(summary.httpMethod || request.http || wrapper.dataset.http || "").toUpperCase();
    var uri = pathOf(request) || String(wrapper.dataset.uri || "").split("?")[0];
    if ((http === "GET" || http === "DELETE") && /mcp/i.test(uri) && !isAgent(wrapper) && wrapper._kind !== "tool" && wrapper._kind !== "model") return true;
    return false;
  }

  function requestLine(wrapper, request) {
    var http = String((request && request.http) || wrapper.dataset.http || "").toUpperCase();
    var uri = pathOf(request) || String(wrapper.dataset.uri || "").split("?")[0];
    if (!uri) return "";
    return (http ? http + " " : "") + uri;
  }

  /* The path is the step. A tool or model name from the step itself is added. An API product name is not. */
  function stepTitle(wrapper, summary, request) {
    var line = requestLine(wrapper, request);
    var named = dividerTitle(wrapper);
    if (named === "Tool call" || named === "Model call") named = "";
    if (line && named) return line + " · " + named;
    if (line) return line;
    if (named) return named;
    var tool = summary.title || "";
    if (!tool || tool === "User request to agent" || tool === "Request") return "Gateway call";
    return tool;
  }

  function retitle(wrapper, summary, request) {
    if (wrapper.dataset.guest === "1") return;
    var el = wrapper.querySelector(".flow-user-text");
    if (!el) return;
    var title = stepTitle(wrapper, summary, request);
    el.textContent = title;
    wrapper.querySelectorAll(".msg-text").forEach(function (node) {
      if (node.textContent === "User request to agent") node.textContent = title;
    });
  }

  function questionText(text, wrapper) {
    if (!text || text === "User request to agent" || text === "Request" || text === "Gateway call") return "";
    if (/^(GET|POST|PUT|DELETE|PATCH)\s+\//.test(text)) return "";
    if (wrapper._agent && (text === wrapper._agent.name || text === wrapper._agent.id)) return "";
    return text;
  }

  function rememberGuest(wrapper, summary) {
    var el = wrapper.querySelector(".flow-user-text");
    var text = el ? el.textContent : "";
    if (summary.guest === true) {
      var spoken = questionText(summary.title || text, wrapper) || questionText(text, wrapper);
      if (spoken) {
        wrapper.dataset.guest = "1";
        wrapper._guestText = spoken;
      }
      return;
    }
    if (!isAgent(wrapper)) return;
    var words = questionText(text, wrapper);
    if (!words) return;
    wrapper.dataset.guest = "1";
    wrapper._guestText = words;
  }

  function freshTurn() {
    if (turn && turn.root && turn.root.isConnected === false) turn = null;
  }

  /* A new question to the agent that already has a row is its own row, even when that row was not a question. */
  function sameGuestAgain(wrapper) {
    freshTurn();
    if (!turn || wrapper.dataset.guest !== "1" || !isAgent(wrapper)) return false;
    return sameAgent(wrapper, turn.root);
  }

  window.decorateFlowAgent = function (wrapper, agent) {
    if (!wrapper || !agent) return;
    wrapper.querySelectorAll(".msg-agent").forEach(function (card) {
      if (card.querySelector(".flow-agent-mark")) return;
      var mark = document.createElement("div");
      mark.className = "flow-agent-mark";
      mark.style.color = agent.color || "inherit";
      var icon = agent.icon ? '<i class="ph ' + agent.icon + '"></i> ' : "";
      mark.innerHTML = icon + (agent.name || agent.id || "");
      card.prepend(mark);
    });
  };

  function stamp(wrapper, summary, request) {
    var end = Number(summary.timestamp || (summary.span && summary.span.end) || 0);
    var ms = Number((summary.span && summary.span.ms) || 0);
    var start = summary.span && summary.span.start != null ? Number(summary.span.start) : NaN;
    if (!end) end = Date.now();
    /* A missing start is 0. Keeping it would draw the row from the epoch to now. */
    if (!start) start = end - (ms || 0);
    wrapper.dataset.start = String(start);
    wrapper.dataset.end = String(end);
    wrapper.dataset.ms = String(ms || Math.max(end - start, 0));
    wrapper.dataset.uri = String((summary.span && summary.span.uri) || request.uri || "").split("?")[0];
    wrapper.dataset.http = String(summary.httpMethod || request.http || "").toUpperCase();
  }

  window.nestAgentCalls = function (wrapper, summary) {
    if (!wrapper) return;
    summary = summary || {};
    var request = requestOf(wrapper);
    var uri = String((summary.span && summary.span.uri) || request.uri || "").split("?")[0];
    var named = summary.agent && summary.agent.match && uri.indexOf(summary.agent.match) >= 0 ? summary.agent : null;
    var matched = agentFromUri(uri) || named;
    var kind = summary.kind || "";
    /* A hotels or API path is a call. Naming an agent somewhere in the flow does not make the row an agent. */
    if (uri && !matched && kind === "agent") kind = "http";
    if (matched && (!kind || kind === "http")) kind = "agent";
    wrapper._agent = matched || (kind === "agent" && !uri ? summary.agent : null) || null;
    wrapper._kind = kind;
    wrapper._calls = Array.isArray(summary.calls) ? summary.calls.slice() : [];
    wrapper._children = wrapper._children || [];
    stamp(wrapper, summary, request);
    rememberGuest(wrapper, summary);

    if (dropped(wrapper, summary, request)) {
      wrapper.remove();
      return;
    }
    retitle(wrapper, summary, request);
    wrapper._label = isAgent(wrapper) ? agentName(wrapper._agent, "") : lineText(wrapper.querySelector(".flow-user-text"));

    freshTurn();
    if (sameGuestAgain(wrapper)) {
      turn = { root: wrapper, inner: wrapper };
      adoptLoose(wrapper);
      return;
    }

    var timed = smallestParent(wrapper);
    if (timed && adopt(timed, wrapper)) {
      if (isAgent(wrapper)) {
        if (!turn) turn = { root: timed, inner: wrapper };
        else turn.inner = wrapper;
        takeCalls(timed, wrapper);
        adoptLoose(wrapper);
      }
      return;
    }

    if (isDifferentQuestion(wrapper)) {
      turn = { root: wrapper, inner: wrapper };
      adoptLoose(wrapper);
      return;
    }

    if (isOuterAgent(wrapper)) {
      var called = turn.root;
      adopt(wrapper, called);
      takeCalls(wrapper, called);
      turn = { root: wrapper, inner: called };
      adoptLoose(wrapper);
      return;
    }

    if (isAgent(wrapper) && turn && !sameAgent(wrapper, turn.root)) {
      var parent = turn.inner && turn.inner !== turn.root && turn.inner.isConnected !== false ? turn.inner : turn.root;
      if (adopt(parent, wrapper)) {
        turn.inner = wrapper;
        takeCalls(parent, wrapper);
        adoptLoose(wrapper);
      }
      return;
    }

    if (isAgent(wrapper)) {
      turn = { root: wrapper, inner: wrapper };
      adoptLoose(wrapper);
      return;
    }

    freshTurn();
    if (!turn) return;
    var open = turn.inner && turn.inner !== turn.root && turn.inner.isConnected !== false ? turn.inner : turn.root;
    adopt(open, wrapper);
  };

  /* A later guest message, to another agent, is its own row. */
  function isDifferentQuestion(wrapper) {
    freshTurn();
    if (!isAgent(wrapper) || !turn || sameAgent(wrapper, turn.root) || wrapper.dataset.guest !== "1") return false;
    var rootText = turn.root._guestText || "";
    var nextText = wrapper._guestText || "";
    return !!(rootText && nextText && rootText !== nextText);
  }

  /* The guest's agent finishes after the agent it called. That later row becomes the root. */
  function isOuterAgent(wrapper) {
    freshTurn();
    if (!isAgent(wrapper) || !turn || sameAgent(wrapper, turn.root) || wrapper.dataset.guest !== "1") return false;
    if (Number(wrapper.dataset.end) <= Number(turn.root.dataset.end) + SLACK_MS) return false;
    var rootText = turn.root._guestText || "";
    var nextText = wrapper._guestText || "";
    if (rootText && nextText && rootText !== nextText) return false;
    return true;
  }

  function smallestParent(wrapper) {
    var start = Number(wrapper.dataset.start);
    var end = Number(wrapper.dataset.end);
    var best = null;
    var bestSpan = Infinity;
    var rows = list().querySelectorAll(".flow-wrapper");
    for (var i = 0; i < rows.length; i++) {
      var other = rows[i];
      if (other === wrapper || other.dataset.nested === "1") continue;
      var otherStart = Number(other.dataset.start);
      var otherEnd = Number(other.dataset.end);
      var span = otherEnd - otherStart;
      if (!inside(start, end, otherStart, otherEnd) || span >= bestSpan) continue;
      best = other;
      bestSpan = span;
    }
    return best;
  }

  function adoptLoose(parent) {
    if (!parent || !list()) return;
    var rows = [];
    list().querySelectorAll(".flow-wrapper").forEach(function (other) { rows.push(other); });
    rows.forEach(function (other) {
      if (other === parent || other.dataset.nested === "1" || isAgent(other)) return;
      adopt(parent, other);
    });
  }

  /* A tool row already sitting on an agent moves to the agent that was called next, when it finished by then. */
  function takeCalls(parent, child) {
    if (!parent || !isAgent(child)) return;
    var end = Number(child.dataset.end);
    (parent._children || []).slice().forEach(function (kid) {
      if (kid === child || isAgent(kid)) return;
      if (Number(kid.dataset.end) <= end + SLACK_MS) moveChild(parent, child, kid);
    });
  }

  function moveChild(from, to, child) {
    from._children = (from._children || []).filter(function (kid) { return kid !== child; });
    child.dataset.nested = "";
    adopt(to, child);
  }

  function adopt(parent, child) {
    if (!parent || !child || child === parent || child.dataset.nested === "1") return false;
    /* A new question to this agent stays on the list. A different agent carrying the same words is a call. */
    if (child.dataset.guest === "1" && isAgent(child) && sameAgent(child, parent)) return false;
    child.dataset.nested = "1";
    child.open = false;
    child.classList.add("flow-nested");
    parent._children = parent._children || [];
    parent._children.push(child);
    hold(parent).appendChild(child);
    openAncestors(parent);
    return true;
  }

  function openAncestors(node) {
    var box = node;
    while (box) {
      if (box.classList && box.classList.contains("flow-wrapper")) box.open = true;
      box = box.parentElement;
    }
  }

  function hold(parent) {
    var found = parent.querySelector(".agent-nested");
    if (found) return found;
    var box = document.createElement("div");
    box.className = "agent-nested";
    parent.querySelector(".flow-body").appendChild(box);
    return box;
  }

})();
