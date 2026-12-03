import {compileModel} from "./studio-logic.js";

const states = ["暂缺理由", "暂有争议", "有理由"];
const name = (model, id) => model.nodes.get(id)?.label || id;

function element(tag, className, ...children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children);
  return node;
}

function button(text, className, action, key) {
  const control = element("button", className, text);
  control.type = "button";
  control.onclick = action;
  if (key) control.dataset.reasonControl = key;
  return control;
}

function badge(text, level) {
  const node = element("span", "mp-reason-badge", text);
  node.dataset.level = level;
  return node;
}

function details(summary, ...body) {
  return element("details", "mp-reason-details", element("summary", "", summary), ...body);
}

/**
 * Mount a scene's local argument. The provided state is portable across mounts.
 * Source, rule and claim IDs come from the validated graph.
 */
export function renderReason(host, graph, {inspect, state = {}, change, download} = {}) {
  const reason = element("section", "mp-reason");
  reason.setAttribute("aria-label", "检验论证");
  host.append(reason);
  if (!graph?.root) {
    reason.append(element("p", "mp-reason-note", "此段还没有可检验的推论。"));
    return reason;
  }

  const model = compileModel(graph);
  const sources = graph.sources;
  const rules = graph.rules;
  const claims = [model.nodes.get(graph.root), ...graph.claims.filter(c => c.id !== graph.root)];
  const sourceIds = new Set(sources.map(s => s.id));
  state.off = [...new Set((state.off || []).filter(id => model.nodes.has(id)))];
  if (!model.incoming.has(state.focus)) state.focus = graph.root;
  const baseline = model.run();
  const sourceDetails = new Map();
  const expanded = new Set();
  const live = element("p", "mp-reason-live");
  live.setAttribute("role", "status");
  const body = element("div", "mp-reason-body");
  reason.append(live, body);

  function toggleLabel(id, off) {
    if (sourceIds.has(id)) return off.has(id) ? "放回" : "暂撤";
    if (model.incoming.has(id)) return off.has(id) ? "解除质疑" : "暂存疑";
    return off.has(id) ? "恢复" : "暂停";
  }

  function setOff(off, key) {
    const before = model.run(new Set(state.off));
    const after = model.run(off);
    state.off = [...off];
    const altered = claims.filter(c => before.get(c.id) !== after.get(c.id));
    live.textContent = altered.length
      ? altered.map(c => c.label + "，" + states[after.get(c.id)]).join("。") + "。"
      : "当前各项判断的支持状态保持不变。";
    redraw(key);
    change?.(state);
  }

  function toggle(id, off, key) {
    const next = new Set(off);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setOff(next, key);
  }

  function focusClaim(id) {
    state.focus = id;
    redraw("claim:" + id);
    change?.(state);
  }

  function toggleControl(id, off, key) {
    const verb = toggleLabel(id, off);
    const control = button(verb, "mp-reason-action", () => toggle(id, off, key), key);
    control.setAttribute("aria-label", verb + "「" + name(model, id) + "」");
    control.setAttribute("aria-pressed", off.has(id));
    return control;
  }

  function openSource(id) {
    const panel = [...reason.querySelectorAll(".mp-reason-material")].find(el => el.dataset.source === id);
    if (panel) {
      const wrapper = panel.closest(".mp-reason-materials");
      if (wrapper) {
        wrapper.open = true;
        expanded.add("materials");
      }
      panel.open = true;
      sourceDetails.set(id, true);
      panel.querySelector("summary").focus();
    }
  }

  function premise(id, values, off) {
    const material = sourceIds.has(id);
    const action = button(name(model, id), "mp-reason-premise",
      () => material ? openSource(id) : focusClaim(id));
    action.dataset.level = values.get(id);
    const what = material ? "的材料与出处" : "的理由";
    action.setAttribute("aria-label", "查看「" + name(model, id) + "」" + what +
      (values.get(id) < 2 ? "，" + states[values.get(id)] : ""));
    if (values.get(id) < 2) {
      action.append(element("small", "", off.has(id) && material ? "已撤" : states[values.get(id)]));
    }
    return action;
  }

  function route(rule, index, values, off) {
    const status = values.get(rule.id);
    const block = element("li", "mp-reason-route");
    block.dataset.level = status;
    const entry = element("div", "mp-reason-route-head",
      element("span", "mp-reason-route-no", String(index + 1)),
      element("strong", "", rule.label),
      badge(off.has(rule.id) ? "已暂停" : ["前提不足", "前提有争议", "仍可用"][status], status),
      toggleControl(rule.id, off, "rule:" + rule.id)
    );
    const links = element("div", "mp-reason-premises",
      element("span", "mp-reason-micro", rule.from.length > 1 ? "这些前提须合用" : "前提"),
      ...rule.from.map(id => premise(id, values, off))
    );
    block.append(entry, links, element("p", "mp-reason-warrant", rule.warrant));
    return block;
  }

  function material(source, off) {
    const kind = source.kind || "材料";
    const panel = element("details", "mp-reason-material");
    panel.dataset.source = source.id;
    panel.dataset.off = String(off.has(source.id));
    panel.open = sourceDetails.get(source.id) || false;
    panel.ontoggle = () => sourceDetails.set(source.id, panel.open);
    panel.append(
      element("summary", "",
        element("small", "mp-reason-kind", kind),
        element("span", "", source.label),
        off.has(source.id) ? badge("已撤", 0) : ""
      ),
      element("p", "", source.detail),
      element("div", "mp-reason-material-actions",
        ...(inspect ? [...new Set(source.refs || [])].map((id, index, refs) =>
          button(refs.length === 1 ? "核对出处" : "核对出处 " + (index + 1), "mp-reason-text-button", () => inspect(id))
        ) : [])
      )
    );
    return element("div", "mp-reason-material-row", panel, toggleControl(source.id, off, "source:" + source.id));
  }

  function groups(title, sub, sets, action, prefix) {
    if (!sets.length) return null;
    const list = element("ul", "mp-reason-sets");
    sets.forEach((ids, i) => {
      const labels = ids.map(id => name(model, id)).join("、");
      list.append(element("li", "", element("span", "", labels),
        action ? button(prefix, "mp-reason-text-button", () => action(ids, i), prefix + i) : ""));
    });
    return element("section", "", element("h5", "", title), element("p", "mp-reason-note", sub), list);
  }

  function conditions(id, off, values) {
    const {supports, cuts} = model.sets(id, off);
    const ways = groups("最少需要的材料", "每组都足以沿当前推法得出这一判断。", supports);
    const stops = groups("能中断所有支持的材料", "撤下任一整组就会中断全部理由。", cuts,
      ids => setOff(new Set([...off, ...ids]), "cut:summary"), "试撤");
    const repairs = groups("怎样重新获得理由", "放回这一组材料、推法或前提，即可恢复一条完整理由。", model.repairs(id, off),
      ids => setOff(new Set([...off].filter(k => !ids.includes(k))), "cut:summary"), "恢复");
    const overview = element("summary", "", "最少需要哪些材料");
    overview.dataset.reasonControl = "cut:summary";
    const box = element("details", "mp-reason-details mp-reason-conditions", overview);
    const sections = values.get(id) === 2 ? [ways, stops] : [repairs];
    box.append(...sections.filter(Boolean));
    if (!box.querySelector("section")) box.append(element("p", "mp-reason-note", "当前没有可用的完整理由。"));
    return box;
  }

  function sensitivity(off, current) {
    const head = element("tr", "", element("th", "", "改变一项"), ...claims.map(c => element("th", "", c.label)));
    const table = element("table", "mp-reason-table");
    table.append(
      element("caption", "mp-reason-note", "每行只改变一项，其余条件照旧。变色格表示相较于当前设置有变化。"),
      element("thead", "", head)
    );
    head.querySelectorAll("th").forEach(th => { th.scope = "col"; });
    const rows = element("tbody");
    for (const node of [...sources, ...rules]) {
      const key = "sensitivity:" + node.id;
      const next = new Set(off);
      if (off.has(node.id)) next.delete(node.id);
      else next.add(node.id);
      const values = model.run(next);
      const action = button(toggleLabel(node.id, off) + " " + node.label, "mp-reason-text-button",
        () => setOff(next, key), key);
      const cell = element("th", "", action);
      cell.scope = "row";
      const row = element("tr", "", cell, ...claims.map(c => {
        const status = values.get(c.id);
        const td = element("td", "", states[status]);
        if (status !== current.get(c.id)) {
          td.dataset.level = status;
          td.append(element("span", "mp-reason-sr", "，有变化"));
        }
        return td;
      }));
      rows.append(row);
    }
    table.append(rows);
    const scroll = element("div", "mp-reason-table-scroll", table);
    scroll.tabIndex = 0;
    scroll.setAttribute("aria-label", "逐项影响对照表");
    scroll.setAttribute("role", "region");
    return details("逐项改变时，哪些判断会受影响", scroll);
  }

  function disclosure(panel, key) {
    panel.open = expanded.has(key);
    panel.ontoggle = () => {
      if (panel.open) expanded.add(key);
      else expanded.delete(key);
    };
    return panel;
  }

  function redraw(key) {
    const off = new Set(state.off);
    const values = model.run(off);
    const selected = model.nodes.get(state.focus);
    const affected = claims.filter(c => values.get(c.id) !== baseline.get(c.id));
    const tabs = element("nav", "mp-reason-tabs");
    tabs.setAttribute("aria-label", "选择要查看的判断");
    claims.forEach(c => {
      const active = c.id === selected.id;
      const focus = button(c.label, "mp-reason-tab", () => focusClaim(c.id), "claim:" + c.id);
      focus.setAttribute("aria-pressed", active);
      focus.append(badge(states[values.get(c.id)], values.get(c.id)));
      tabs.append(focus);
    });

    const lead = element("header", "mp-reason-bar",
      element("p", "", off.size
        ? (affected.length ? affected.map(c => c.label + "，" + states[values.get(c.id)]).join("。") + "。"
          : "各项判断的支持状态仍然保留。")
        : "撤下一项材料或暂停一种推法，看看理由怎样变化。"),
      off.size ? button("全部放回", "mp-reason-text-button", () => setOff(new Set(), "claim:" + selected.id)) : ""
    );

    const incoming = model.incoming.get(selected.id);
    const surviving = incoming.filter(r => values.get(r.id) === 2).length;
    const guide = incoming.length > 1
      ? "每条推法都可独立提供理由。当前完整可用 " + surviving + " 条。"
      : (surviving ? "这条推法的前提目前齐全。" : "这条推法目前无法独立提供完整理由。");
    const reader = element("div", "mp-reason-reading",
      element("div", "mp-reason-conclusion",
        element("div", "mp-reason-conclusion-head",
          element("h4", "", selected.label),
          badge(states[values.get(selected.id)], values.get(selected.id))),
        element("p", "", selected.detail)
      ),
      element("p", "mp-reason-note", guide),
      element("ol", "mp-reason-routes", ...incoming.map((rule, i) => route(rule, i, values, off)))
    );

    const relevant = model.ancestors(selected.id);
    const present = sources.filter(s => relevant.has(s.id) || off.has(s.id));
    const other = sources.filter(s => !present.includes(s));
    const materialList = element("aside", "mp-reason-citations",
      element("h4", "", "材料与出处"), ...present.map(s => material(s, off))
    );
    if (other.length) {
      const extra = disclosure(details("其他材料", ...other.map(s => material(s, off))), "materials");
      extra.classList.add("mp-reason-materials");
      materialList.append(extra);
    }

    const footerActions = element("div", "mp-reason-bar mp-reason-footer",
      element("p", "mp-reason-note", [graph.boundary, "状态说明这份论证目前有哪些理由。"].filter(Boolean).join(" ")),
      download ? button("导出 Argdown", "mp-reason-text-button", download) : ""
    );
    body.replaceChildren(
      lead, tabs, element("div", "mp-reason-grid", reader, materialList),
      disclosure(conditions(selected.id, off, values), "conditions"),
      disclosure(sensitivity(off, values), "sensitivity"),
      footerActions
    );
    if (key) [...reason.querySelectorAll("[data-reason-control]")]
      .find(control => control.dataset.reasonControl === key)?.focus({preventScroll: true});
  }

  redraw();
  return reason;
}
