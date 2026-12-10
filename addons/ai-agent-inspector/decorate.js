/* Names an agent lane, and draws one timeline when an agent calls another.
   A gateway call made while an agent request is open is taken off the main list and placed on that agent.
   The clock alone misses it: a row is often 0ms, and the call is recorded later. */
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

  /* A call belongs to an agent when it starts with that request, even if the recorded duration is 0. */
  function startedDuring(child, parent) {
    if (!parent) return false;
    var opened = Number(parent.dataset.start);
    if (!opened) return true;
    return Number(child.dataset.start) >= opened - SLACK_MS;
  }

  function mcpUri(wrapper) {
    return /mcp/i.test(wrapper.dataset.uri || "");
  }

  function dropped(wrapper, summary) {
    if (summary.hidden) return true;
    var method = summary.method || "";
    if (method === "initialize" || method === "notifications/initialized") return true;
    var http = String(summary.httpMethod || wrapper.dataset.http || "").toUpperCase();
    if ((http === "GET" || http === "DELETE") && mcpUri(wrapper) && !isAgent(wrapper) && wrapper._kind !== "tool" && wrapper._kind !== "model") return true;
    return false;
  }

  function retitle(wrapper, summary) {
    if (summary.guest) return;
    var el = wrapper.querySelector(".flow-user-text");
    if (!el || el.textContent !== "User request to agent") return;
    el.textContent = summary.title || "Gateway call";
  }

  function freshTurn() {
    if (turn && turn.root && turn.root.isConnected === false) turn = null;
  }

  /* Another message to the same agent starts a new row. A different agent is a call the open one made. */
  function sameGuestAgain(wrapper) {
    freshTurn();
    return isAgent(wrapper) && turn && wrapper.dataset.guest === "1" && sameAgent(wrapper, turn.root);
  }

  function opensTurn(wrapper) {
    freshTurn();
    if (!isAgent(wrapper)) return false;
    if (!turn) return true;
    return false;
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

  window.nestAgentCalls = function (wrapper, summary) {
    var span = summary && summary.span;
    if (!wrapper || !span || !span.end) return;
    summary = summary || {};
    wrapper.dataset.start = String(span.start);
    wrapper.dataset.end = String(span.end);
    wrapper.dataset.ms = String(span.ms || (span.end - span.start) || 0);
    wrapper.dataset.uri = span.uri || "";
    wrapper.dataset.http = String(summary.httpMethod || "").toUpperCase();
    if (summary.guest) wrapper.dataset.guest = "1";
    wrapper._agent = summary.agent || null;
    wrapper._kind = summary.kind || (summary.agent ? "agent" : "");
    wrapper._calls = Array.isArray(summary.calls) ? summary.calls.slice() : [];
    wrapper._children = wrapper._children || [];
    wrapper._label = isAgent(wrapper) ? agentName(wrapper._agent, "") : (summary.title || "");

    if (dropped(wrapper, summary)) {
      wrapper.remove();
      return;
    }
    retitle(wrapper, summary);

    var tags = summary.tags || [];
    if (tags.indexOf("agent-card") >= 0 && tags.indexOf("complete-flow") < 0) return;

    freshTurn();
    if (sameGuestAgain(wrapper)) {
      turn = { root: wrapper, inner: wrapper };
      draw(wrapper);
      return;
    }

    var timed = smallestParent(wrapper);
    if (timed) {
      adopt(timed, wrapper);
      if (isAgent(wrapper)) {
        if (!turn) turn = { root: timed, inner: wrapper };
        else turn.inner = wrapper;
        adoptLoose(wrapper);
      }
      draw(timed);
      return;
    }

    if (opensTurn(wrapper)) {
      turn = { root: wrapper, inner: wrapper };
      adoptLoose(wrapper);
      draw(wrapper);
      return;
    }

    var parent = openParent(wrapper);
    if (parent) {
      adopt(parent, wrapper);
      if (isAgent(wrapper)) {
        turn.inner = wrapper;
        adoptLoose(wrapper);
      }
      draw(parent);
      return;
    }

    // This agent started first, but its row arrived after a call it made.
    if (isAgent(wrapper) && turn && !sameAgent(wrapper, turn.root) && startedDuring(turn.root, wrapper)) {
      var previousInner = turn.inner;
      adopt(wrapper, turn.root);
      turn = {
        root: wrapper,
        inner: previousInner && previousInner !== wrapper && previousInner.isConnected !== false ? previousInner : wrapper,
      };
      adoptLoose(turn.inner);
      draw(wrapper);
      return;
    }

    if (isAgent(wrapper)) turn = { root: wrapper, inner: wrapper };
    adoptLoose(isAgent(wrapper) ? wrapper : null);
    draw(wrapper);
  };

  /* The guest's agent stays the root. A tool or model call goes to the agent that is working. */
  function openParent(wrapper) {
    freshTurn();
    if (!turn) return null;
    if (isAgent(wrapper)) {
      return startedDuring(wrapper, turn.root) ? turn.root : null;
    }
    if (turn.inner && turn.inner !== turn.root && turn.inner.isConnected !== false && startedDuring(wrapper, turn.inner)) return turn.inner;
    if (startedDuring(wrapper, turn.root)) return turn.root;
    return null;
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
    var rows = list().querySelectorAll(".flow-wrapper");
    for (var i = 0; i < rows.length; i++) {
      var other = rows[i];
      if (other === parent || other.dataset.nested === "1" || isAgent(other)) continue;
      if (startedDuring(other, parent)) adopt(parent, other);
    }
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
