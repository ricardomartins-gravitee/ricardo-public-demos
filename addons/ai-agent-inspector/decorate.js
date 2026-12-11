/* Names an agent lane, and draws one timeline when an agent calls another.
   A gateway call made while an agent request is open is taken off the main list and placed on that agent.
   The call is often recorded before the agent row, and a row is often 0ms, so a clock span is not what decides.
   A row keeps the guest's words only when the guest sent them. */
(function () {
  var SLACK_MS = 400;
  var turn = null;

  function list() {
    return document.getElementById("stepsContainer");
  }

  function agentName(agent, fallback) {
    return (agent && (agent.name || agent.id)) || fallback || "Agent";
  }

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
    });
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
    var left = a && a._agent && (a._agent.id || a._agent.match);
    var right = b && b._agent && (b._agent.id || b._agent.match);
    return !!(left && right && left === right);
  }

  function lineText(node) {
    return String((node && node.textContent) || "").replace(/\s+/g, " ").trim();
  }

  function requestOf(wrapper) {
    var nodes = wrapper.querySelectorAll(".arrow-label");
    for (var i = 0; i < nodes.length; i++) {
      var found = lineText(nodes[i]).match(/^(GET|POST|PUT|DELETE|PATCH)\s+(\S+)/i);
      if (found) return { http: found[1].toUpperCase(), uri: found[2] };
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

  function dropped(wrapper, summary, request) {
    if (summary.hidden) return true;
    var method = summary.method || "";
    var dividers = wrapper.querySelectorAll(".divider-label");
    for (var i = 0; i < dividers.length; i++) {
      var text = lineText(dividers[i]);
      if (text === "MCP — initialize" || text === "MCP — notifications/initialized") return true;
    }
    if (method === "initialize" || method === "notifications/initialized") return true;
    var http = String(summary.httpMethod || request.http || wrapper.dataset.http || "").toUpperCase();
    var uri = request.uri || wrapper.dataset.uri || "";
    if ((http === "GET" || http === "DELETE") && /mcp/i.test(uri) && !isAgent(wrapper) && wrapper._kind !== "tool" && wrapper._kind !== "model") return true;
    return false;
  }

  function chosenTitle(wrapper, summary, request) {
    if (summary.title && summary.title !== "User request to agent") return summary.title;
    var named = dividerTitle(wrapper);
    if (named) return named;
    if (request.http && request.uri) return request.http + " " + request.uri;
    if (request.uri) return request.uri;
    return "Gateway call";
  }

  function retitle(wrapper, summary, request) {
    if (wrapper.dataset.guest === "1") return;
    var el = wrapper.querySelector(".flow-user-text");
    if (!el) return;
    if (el.textContent !== "User request to agent" && el.textContent !== "Request") return;
    var title = chosenTitle(wrapper, summary, request);
    el.textContent = title;
    wrapper.querySelectorAll(".msg-text").forEach(function (node) {
      if (node.textContent === "User request to agent") node.textContent = title;
    });
  }

  function rememberGuest(wrapper, summary) {
    var el = wrapper.querySelector(".flow-user-text");
    var text = el ? el.textContent : "";
    if (summary.guest === true) {
      wrapper.dataset.guest = "1";
      wrapper._guestText = summary.title || text;
      return;
    }
    if (summary.guest === false || !isAgent(wrapper)) return;
    if (!text || text === "User request to agent" || text === "Request") return;
    if (wrapper._agent && (text === wrapper._agent.name || text === wrapper._agent.id)) return;
    wrapper.dataset.guest = "1";
    wrapper._guestText = text;
  }

  function freshTurn() {
    if (turn && turn.root && turn.root.isConnected === false) turn = null;
  }

  /* Another message to the same agent starts a new row. */
  function sameGuestAgain(wrapper) {
    freshTurn();
    return isAgent(wrapper) && turn && wrapper.dataset.guest === "1" && turn.root.dataset.guest === "1" && sameAgent(wrapper, turn.root);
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
    if (!end) end = Date.now();
    var ms = Number((summary.span && summary.span.ms) || 0);
    var start = summary.span && summary.span.start != null ? Number(summary.span.start) : end - ms;
    wrapper.dataset.start = String(start);
    wrapper.dataset.end = String(end);
    wrapper.dataset.ms = String(ms || (end - start) || 0);
    wrapper.dataset.uri = (summary.span && summary.span.uri) || request.uri || "";
    wrapper.dataset.http = String(summary.httpMethod || request.http || "").toUpperCase();
  }

  window.nestAgentCalls = function (wrapper, summary) {
    if (!wrapper) return;
    summary = summary || {};
    var request = requestOf(wrapper);
    var uri = (summary.span && summary.span.uri) || request.uri || "";
    wrapper._agent = summary.agent || agentFromUri(uri) || null;
    wrapper._kind = summary.kind || (wrapper._agent ? "agent" : "");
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

    var tags = summary.tags || [];
    if (tags.indexOf("agent-card") >= 0 && tags.indexOf("complete-flow") < 0) return;

    freshTurn();
    if (sameGuestAgain(wrapper)) {
      turn = { root: wrapper, inner: wrapper };
      adoptLoose(wrapper);
      draw(wrapper);
      return;
    }

    var timed = smallestParent(wrapper);
    if (timed) {
      adopt(timed, wrapper);
      if (isAgent(wrapper)) {
        if (!turn) turn = { root: timed, inner: wrapper };
        else turn.inner = wrapper;
        takeCalls(timed, wrapper);
        adoptLoose(wrapper);
      }
      draw(timed);
      return;
    }

    if (isDifferentQuestion(wrapper)) {
      turn = { root: wrapper, inner: wrapper };
      adoptLoose(wrapper);
      draw(wrapper);
      return;
    }

    if (isOuterAgent(wrapper)) {
      var called = turn.root;
      adopt(wrapper, called);
      takeCalls(wrapper, called);
      turn = { root: wrapper, inner: called };
      adoptLoose(wrapper);
      draw(wrapper);
      draw(called);
      return;
    }

    if (isAgent(wrapper) && turn && !sameAgent(wrapper, turn.root)) {
      var parent = turn.inner && turn.inner !== turn.root && turn.inner.isConnected !== false ? turn.inner : turn.root;
      adopt(parent, wrapper);
      turn.inner = wrapper;
      takeCalls(parent, wrapper);
      adoptLoose(wrapper);
      draw(parent);
      draw(wrapper);
      return;
    }

    if (isAgent(wrapper)) {
      turn = { root: wrapper, inner: wrapper };
      adoptLoose(wrapper);
      draw(wrapper);
      return;
    }

    freshTurn();
    if (!turn) return;
    var open = turn.inner && turn.inner !== turn.root && turn.inner.isConnected !== false ? turn.inner : turn.root;
    adopt(open, wrapper);
    draw(open);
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
    if (!parent || !child || child === parent || child.dataset.nested === "1") return;
    child.dataset.nested = "1";
    child.open = false;
    child.classList.add("flow-nested");
    parent._children = parent._children || [];
    parent._children.push(child);
    hold(parent).appendChild(child);
    openAncestors(parent);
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

  function calledNames(parent) {
    var names = [];
    function add(agent) {
      var name = agentName(agent, "");
      if (name && names.indexOf(name) < 0) names.push(name);
    }
    (parent._calls || []).forEach(function (call) { add(call.label ? { name: call.label } : call.agent); });
    (parent._children || []).forEach(function (child) {
      add(isAgent(child) ? child._agent : { name: child._label || "" });
    });
    return names;
  }

  function noteCalled(parent) {
    var names = calledNames(parent);
    var summary = parent.querySelector(".flow-summary");
    if (!summary) return;
    var note = summary.querySelector(".flow-called");
    if (!names.length) {
      if (note) note.remove();
      return;
    }
    if (!note) {
      note = document.createElement("span");
      note.className = "flow-called";
      summary.appendChild(note);
    }
    note.textContent = "called " + names.join(", ");
  }

  function draw(parent) {
    var origin = Number(parent.dataset.start);
    var dur = Math.max(Number(parent.dataset.end) - origin, 1);
    var rows = [{
      agent: parent._agent,
      start: origin,
      end: Number(parent.dataset.end),
      label: agentName(parent._agent, "Agent"),
      kind: "self"
    }];
    (parent._calls || []).forEach(function (call) {
      rows.push({
        agent: call.agent,
        start: call.start,
        end: call.end,
        label: call.label || agentName(call.agent, call.kind === "model" ? "Model call" : call.kind === "tool" ? "Tool call" : "Agent"),
        kind: "call"
      });
    });
    (parent._children || []).forEach(function (child, index) {
      rows.push({
        agent: child._agent,
        start: Number(child.dataset.start),
        end: Number(child.dataset.end),
        label: child._label || agentName(child._agent, "Gateway call"),
        kind: "child",
        index: index
      });
    });
    if (rows.length < 2) return;

    var box = parent.querySelector(".agent-timeline");
    if (!box) {
      box = document.createElement("div");
      box.className = "agent-timeline";
      var body = parent.querySelector(".flow-body");
      body.insertBefore(box, body.firstChild);
    }
    box.innerHTML = rows.map(function (row) { return bar(row, origin, dur); }).join("");
    box.querySelectorAll(".tl-bar.is-child").forEach(function (el) {
      el.addEventListener("click", function (event) {
        event.preventDefault();
        event.stopPropagation();
        var child = parent._children[Number(el.getAttribute("data-child"))];
        if (child) child.open = !child.open;
      });
    });
    parent.open = true;
    noteCalled(parent);
  }

  function bar(row, origin, dur) {
    var left = Math.max(0, Math.min(98, ((row.start - origin) / dur) * 100));
    var width = Math.max(2, Math.min(100 - left, ((row.end - row.start) / dur) * 100));
    var color = (row.agent && row.agent.color) || "#64748b";
    var icon = row.agent && /^ph-[\w-]+$/.test(row.agent.icon || "") ? '<i class="ph ' + row.agent.icon + '"></i>' : "";
    var child = row.kind === "child" ? ' data-child="' + row.index + '" class="tl-bar is-child"' : ' class="tl-bar"';
    var title = esc(row.label + (row.end > row.start ? " · " + (row.end - row.start) + "ms" : ""));
    return '<div class="tl-row"><span class="tl-name" style="color:' + esc(color) + '">' + icon + esc(row.label) +
      '</span><span class="tl-track"><span' + child + ' title="' + title + '" style="left:' + left.toFixed(2) +
      '%;width:' + width.toFixed(2) + '%;background:' + esc(color) + '"></span></span></div>';
  }
})();
