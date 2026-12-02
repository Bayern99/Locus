import {button, modal} from "./plates.js";
import {chip, el} from "./reason-views.js";

const routeStatus = ["缺少前提", "前提有争议", "前提齐备"];
const currentStatus = ["暂缺完整理由", "只剩受争议的理由", "仍有完整理由"];

export function personalRule(v, slot, {key, version, shelf, follow}) {
  const recordKey = "personal/" + key + "/" + version;
  let current = shelf.draft(recordKey);
  let expanded = shelf.draft(recordKey + "/expanded") !== false;
  const available = [...v.ans.sources, ...v.ans.claims].map(node => node.id);
  const selectables = new Set(available);
  const ordinal = ["一", "二"];

  function state(route) {
    return Math.min(...route.premises.map(id => v.values.get(id) ?? 0));
  }

  function evidenceStatus(value, message) {
    const marker = el("span", "r-state", message);
    marker.dataset.value = value;
    return marker;
  }

  function returnToBook() {
    const text = [
      "请核查我自己的推论「" + current.conclusion + "」。",
      ...current.routes.map((route, index) =>
        "理由" + ordinal[index] + "合用这些前提「" + route.premises.map(v.label).join("、") + "」。" +
        "我的推法是「" + route.reason + "」。"),
      "我的改判条件是「" + current.test + "」。",
    ].join("");
    follow(current.target, text, [...new Set(current.routes.flatMap(route => route.premises))]);
  }

  function render() {
    slot.replaceChildren();
    if (!current) return;
    const entries = current.routes.map(route => ({route, value: state(route)}));
    const value = Math.max(...entries.map(entry => entry.value));
    const status = evidenceStatus(value, currentStatus[value]);
    status.setAttribute("aria-live", "polite");
    const summary = el("summary", "pr-summary",
      el("span", "pr-caption", "我的推论"),
      el("strong", "pr-conclusion", current.conclusion), status);
    const details = el("details", "pr-reading", summary);
    details.open = expanded;
    details.ontoggle = () => {
      if (!details.isConnected || expanded === details.open) return;
      expanded = details.open;
      shelf.save(recordKey + "/expanded", expanded);
    };
    const routes = el("div", "pr-routes");
    for (const [index, {route, value}] of entries.entries()) {
      const premises = el("div", "reason-options pr-premises",
        ...route.premises.map(id => chip(v, id)));
      const heading = el("div", "pr-route-head",
        el("b", "", entries.length === 1 ? "理由" : "理由" + ordinal[index]),
        evidenceStatus(value, routeStatus[value]));
      routes.append(el("section", "pr-route", heading, el("p", "", route.reason), premises));
    }
    const tools = el("div", "pr-tools",
      button("修改", () => edit(current.target), "link"),
      button("回原书检验 →", returnToBook, "link"));
    const body = el("div", "pr-body", el("small","","按你选定的前提重算。前提齐备时，仍须检验它们能否支持你的判断。"), routes,
      el("p", "pr-test", el("b", "", "改判条件"), current.test), tools);
    details.append(body);
    slot.append(details);
  }

  function textArea(value, label, placeholder, maxLength, rows) {
    const area = el("textarea");
    area.value = value || "";
    area.placeholder = placeholder;
    area.maxLength = maxLength;
    area.rows = rows;
    return {area, label: el("label", "", label, area)};
  }

  function edit(id, fresh = false) {
    const previous = fresh ? null : current;
    const {body, dialog} = modal("写我的推论", "reason-form personal-rule-form");
    const conclusion = textArea(previous?.conclusion, "你的判断", "写出你想检验的一句话。", 130, 2);
    const test = textArea(previous?.test, "什么发现会让你改判？", "说清楚要检查什么，以及怎样的结果会改变判断。", 150, 2);
    const routes = [];
    const controls = el("div", "pr-form-controls");
    const explanation = el("p", "r-muted", "勾选同一条理由所需的全部前提。若另有独立理由，可以再加一条。");
    const list = el("div", "pr-form-routes");
    const feedback = el("p", "pr-feedback");
    feedback.setAttribute("role", "status");

    function routeEditor(index, initial) {
      const saved = new Set(initial.premises);
      const reason = textArea(initial.reason, "这些前提怎样支持你的判断？",
        "说明由前提推到判断的那一步。", 180, 2);
      const options = el("div", "pr-options");
      const inputs = available.map(nodeId => {
        const check = el("input");
        check.type = "checkbox";
        check.value = nodeId;
        check.checked = saved.has(nodeId);
        const label = el("label", "",
          check, el("span", "", v.label(nodeId)),
          el("small", "", v.m.incoming.has(nodeId) ? "判断" : "材料"));
        options.append(label);
        return check;
      });
      const field = el("fieldset", "pr-edit-route",
        el("legend", "", "理由" + ordinal[index]), reason.label,
        el("details", "pr-pick", el("summary"), options));
      const picker = field.querySelector("details");
      picker.open = !saved.size;
      function count() {
        const picked = inputs.filter(input => input.checked);
        picker.querySelector("summary").textContent = "选取前提 · 已选 " + picked.length + " 项";
      }
      options.onchange = count;
      count();
      if (index === 1) field.append(button("移除第二条理由", () => {
        routes.pop();
        field.remove();
        addSecond.hidden = false;
        addSecond.focus();
      }, "link"));
      list.append(field);
      routes.push({reason: reason.area, inputs, picker});
      return reason.area;
    }

    const addSecond = button("＋ 另加一条理由", () => {
      addSecond.hidden = true;
      routeEditor(1, {premises: [], reason: ""}).focus();
    }, "link");
    addSecond.hidden = previous?.routes.length === 2;
    function save() {
      if (!conclusion.area.value.trim()) {
        feedback.textContent = "请先写下你要检验的判断。";
        conclusion.area.focus();
        return;
      }
      const selected = [];
      for (const route of routes) {
        const reason = route.reason.value.trim();
        const premises = route.inputs.filter(input => input.checked).map(input => input.value);
        if (!reason || !premises.length) {
          feedback.textContent = "每条理由都须说明怎样推，并至少选取一项前提。";
          if (!reason) route.reason.focus();
          else {
            route.picker.open = true;
            route.inputs[0].focus();
          }
          return;
        }
        selected.push({reason, premises});
      }
      if (!test.area.value.trim()) {
        feedback.textContent = "请写出会让你改判的发现。";
        test.area.focus();
        return;
      }
      const target = selected[0].premises.includes(id) ? id : selected[0].premises[0];
      current = shelf.append("personal-rule", {
        reading: key, versionId: version, title: v.ans.title, target, routes: selected,
        conclusion: conclusion.area.value.trim(), test: test.area.value.trim(),
        off: [...v.off], values: Object.fromEntries(v.values),
      });
      shelf.save(recordKey, current);
      expanded = true;
      shelf.save(recordKey + "/expanded", true);
      dialog.close();
      render();
      slot.querySelector("summary").focus();
    }
    const seed = selectables.has(id) ? [id] :
      (v.m.nodes.get(id)?.from || []).filter(parent => selectables.has(parent));
    const initialRoutes = previous?.routes || [{reason: "", premises: seed}];
    initialRoutes.forEach((route, index) => routeEditor(index, route));
    const submit = button("保存我的推论", save, "r-action");
    controls.append(submit, button("取消", () => dialog.close(), "link"), feedback);
    body.append(conclusion.label, explanation, list, addSecond, test.label, controls);
    conclusion.area.focus();
  }

  function restore(entry) {
    if (entry?.reading !== key || entry.versionId !== version) return false;
    current = entry;
    expanded = true;
    shelf.save(recordKey, entry);
    shelf.save(recordKey + "/expanded", true);
    const old = new Set(entry.off);
    const revive = [...v.off].filter(id => !old.has(id));
    const pause = [...old].filter(id => !v.off.has(id));
    if (revive.length) v.change(revive, false);
    if (pause.length) v.change(pause, true);
    if (!revive.length && !pause.length) render();
    return true;
  }

  return {edit, render, restore};
}
