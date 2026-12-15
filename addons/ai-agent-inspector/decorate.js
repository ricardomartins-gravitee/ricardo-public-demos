/* One guest question is one row, grouped by the gateway request id.
   Calls that forwarded that id are steps of the row: the guest, the agent, and MCP.
   A different request id is a different question. Nothing is joined by time. */
(function () {
  var ROLES = { human: "Human", agent: "Agent", mcp: "MCP", api: "API" };

  function list() {
    return document.getElementById("stepsContainer");
  }

  function lineText(node) {
    return String((node && node.textContent) || "").replace(/\s+/g, " ").trim();
  }

  function pathOf(value) {
    return String(value || "").split("?")[0];
  }

  function untitled(text) {
    return !text || text === "User request to agent" || text === "Request" || text === "Gateway call" || /^(GET|POST|PUT|DELETE|PATCH)\s+\//.test(text);
  }

  function dropped(summary) {
    if (!summary || summary.hidden) return true;
    var tags = summary.tags || [];
    if (tags.indexOf("agent-card") >= 0 && tags.indexOf("complete-flow") < 0) return true;
    return false;
  }

  function findRow(id, self) {
    var box = list();
    if (!box || !id) return null;
    var rows = box.querySelectorAll(".flow-wrapper");
    for (var i = 0; i < rows.length; i++) {
      if (rows[i] !== self && rows[i].dataset.group === id) return rows[i];
    }
    return null;
  }

  function whoList(row) {
    var found = row.querySelector(".who-list");
    if (found) return found;
    var box = document.createElement("div");
    box.className = "who-list";
    var body = row.querySelector(".flow-body");
    if (!body) return box;
    if (body.firstChild) body.insertBefore(box, body.firstChild);
    else body.appendChild(box);
    return box;
  }

  function peopleOf(summary) {
    if (summary.who && summary.who.length) return summary.who;
    var people = [];
    var title = summary.title || "";
    var line = pathOf((summary.span && summary.span.uri) || "");
    var http = String(summary.httpMethod || "").toUpperCase();
    if (http && line) line = http + " " + line;
    if (summary.guest && title && !untitled(title)) people.push({ role: "human", who: "Guest", what: title });
    if (summary.kind === "agent" && summary.agent) {
      people.push({ role: "agent", who: summary.agent.name || summary.agent.id || "Agent", what: line });
    } else if (summary.kind === "tool" || summary.kind === "mcp") {
      people.push({ role: "mcp", who: title && title !== line ? title : "MCP", what: line || title });
    } else if (summary.kind === "model") {
      people.push({ role: "agent", who: title || "Model", what: line });
    } else if (line || title) {
      people.push({ role: "api", who: "API", what: line || title });
    }
    return people;
  }

  function addPerson(row, person) {
    if (!person || !person.role) return;
    var role = ROLES[person.role] ? person.role : "api";
    var who = person.who || "";
    var what = String(person.what || person.line || "");
    if (role !== "human") what = pathOf(what);
    if (!what && role !== "human") return;
    var key = role + "\n" + who + "\n" + what;
    row._whoKeys = row._whoKeys || {};
    if (row._whoKeys[key]) return;
    row._whoKeys[key] = true;
    var step = document.createElement("div");
    step.className = "who who-" + role;
    var roleEl = document.createElement("span");
    roleEl.className = "who-role";
    roleEl.textContent = ROLES[role];
    var nameEl = document.createElement("span");
    nameEl.className = "who-name";
    nameEl.textContent = who;
    var whatEl = document.createElement("span");
    whatEl.className = "who-what";
    whatEl.textContent = what;
    step.appendChild(roleEl);
    step.appendChild(nameEl);
    step.appendChild(whatEl);
    if (person.ms) {
      var timeEl = document.createElement("span");
      timeEl.className = "who-time";
      timeEl.textContent = String(person.ms) + "ms";
      step.appendChild(timeEl);
    }
    whoList(row).appendChild(step);
    if (role === "human" && what) {
      var title = row.querySelector(".flow-user-text");
      if (title) title.textContent = what;
      row.dataset.guest = "1";
    }
  }

  function nameTheRow(row) {
    var title = row.querySelector(".flow-user-text");
    if (!title || row.dataset.guest === "1") return;
    var what = row.querySelector(".who-what");
    if (what && lineText(what)) title.textContent = lineText(what);
  }

  window.groupByRequest = function (wrapper, summary) {
    if (!wrapper) return;
    summary = summary || {};
    if (dropped(summary)) {
      wrapper.remove();
      return;
    }
    var id = summary.groupId || "";
    var row = findRow(id, wrapper);
    if (row) {
      peopleOf(summary).forEach(function (person) { addPerson(row, person); });
      nameTheRow(row);
      wrapper.remove();
      return;
    }
    if (id) wrapper.dataset.group = id;
    peopleOf(summary).forEach(function (person) { addPerson(wrapper, person); });
    nameTheRow(wrapper);
  };
})();
