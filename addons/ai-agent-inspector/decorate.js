/* Names an agent lane, and draws one timeline when an agent calls another.
   A call that happened during another call is taken off the main list and placed on that call's clock. */
(function () {
  var SLACK_MS = 400;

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
    wrapper.dataset.start = String(span.start);
    wrapper.dataset.end = String(span.end);
    wrapper.dataset.ms = String(span.ms || (span.end - span.start) || 0);
    wrapper._agent = summary.agent || null;
    wrapper._calls = Array.isArray(summary.calls) ? summary.calls.slice() : [];
    wrapper._children = wrapper._children || [];

    var tags = summary.tags || [];
    if (tags.indexOf("agent-card") >= 0 && tags.indexOf("complete-flow") < 0) return;

    var parent = smallestParent(wrapper);
    if (parent) {
      adopt(parent, wrapper);
      draw(parent);
      return;
    }
    adoptContained(wrapper);
    draw(wrapper);
  };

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

  function adoptContained(parent) {
    var start = Number(parent.dataset.start);
    var end = Number(parent.dataset.end);
    var rows = list().querySelectorAll(".flow-wrapper");
    for (var i = 0; i < rows.length; i++) {
      var other = rows[i];
      if (other === parent || other.dataset.nested === "1") continue;
      if (inside(Number(other.dataset.start), Number(other.dataset.end), start, end)) adopt(parent, other);
    }
  }

  function adopt(parent, child) {
    if (child.dataset.nested === "1") return;
    child.dataset.nested = "1";
    child.open = false;
    child.classList.add("flow-nested");
    parent._children = parent._children || [];
    parent._children.push(child);
    hold(parent).appendChild(child);
    parent.open = true;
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
    (parent._calls || []).forEach(function (call) { add(call.agent); });
    (parent._children || []).forEach(function (child) { add(child._agent); });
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
        label: agentName(call.agent, "Agent"),
        kind: "call"
      });
    });
    (parent._children || []).forEach(function (child, index) {
      rows.push({
        agent: child._agent,
        start: Number(child.dataset.start),
        end: Number(child.dataset.end),
        label: agentName(child._agent, "Agent"),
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
