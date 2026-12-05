"use strict";
(() => {
  // node_modules/.pnpm/d3-dispatch@3.0.2/node_modules/d3-dispatch/dist/d3-dispatch.mjs
  var noop = { value: () => {
  } };
  function dispatch() {
    for (var i = 0, n = arguments.length, _ = {}, t; i < n; ++i) {
      if (!(t = arguments[i] + "") || t in _ || /[\s.]/.test(t)) throw new Error("illegal type: " + t);
      _[t] = [];
    }
    return new Dispatch(_);
  }
  function Dispatch(_) {
    this._ = _;
  }
  function parseTypenames(typenames, types) {
    return typenames.trim().split(/^|\s+/).map(function(t) {
      var name = "", i = t.indexOf(".");
      if (i >= 0) name = t.slice(i + 1), t = t.slice(0, i);
      if (t && !types.hasOwnProperty(t)) throw new Error("unknown type: " + t);
      return { type: t, name };
    });
  }
  Dispatch.prototype = dispatch.prototype = {
    constructor: Dispatch,
    on: function(typename, callback) {
      var _ = this._, T = parseTypenames(typename + "", _), t, i = -1, n = T.length;
      if (arguments.length < 2) {
        while (++i < n) if ((t = (typename = T[i]).type) && (t = get(_[t], typename.name))) return t;
        return;
      }
      if (callback != null && typeof callback !== "function") throw new Error("invalid callback: " + callback);
      while (++i < n) {
        if (t = (typename = T[i]).type) _[t] = set(_[t], typename.name, callback);
        else if (callback == null) for (t in _) _[t] = set(_[t], typename.name, null);
      }
      return this;
    },
    copy: function() {
      var copy = {}, _ = this._;
      for (var t in _) copy[t] = _[t].slice();
      return new Dispatch(copy);
    },
    call: function(type, that) {
      if ((n = arguments.length - 2) > 0) for (var args = new Array(n), i = 0, n, t; i < n; ++i) args[i] = arguments[i + 2];
      if (!this._.hasOwnProperty(type)) throw new Error("unknown type: " + type);
      for (t = this._[type], i = 0, n = t.length; i < n; ++i) t[i].value.apply(that, args);
    },
    apply: function(type, that, args) {
      if (!this._.hasOwnProperty(type)) throw new Error("unknown type: " + type);
      for (var t = this._[type], i = 0, n = t.length; i < n; ++i) t[i].value.apply(that, args);
    }
  };
  function get(type, name) {
    for (var i = 0, n = type.length, c2; i < n; ++i) {
      if ((c2 = type[i]).name === name) {
        return c2.value;
      }
    }
  }
  function set(type, name, callback) {
    for (var i = 0, n = type.length; i < n; ++i) {
      if (type[i].name === name) {
        type[i] = noop, type = type.slice(0, i).concat(type.slice(i + 1));
        break;
      }
    }
    if (callback != null) type.push({ name, value: callback });
    return type;
  }

  // node_modules/.pnpm/d3-selection@3.0.1/node_modules/d3-selection/dist/d3-selection.mjs
  var xhtml = "http://www.w3.org/1999/xhtml";
  var namespaces = {
    svg: "http://www.w3.org/2000/svg",
    xhtml,
    xlink: "http://www.w3.org/1999/xlink",
    xml: "http://www.w3.org/XML/1998/namespace",
    xmlns: "http://www.w3.org/2000/xmlns/"
  };
  function namespace(name) {
    var prefix = name += "", i = prefix.indexOf(":");
    if (i >= 0 && (prefix = name.slice(0, i)) !== "xmlns") name = name.slice(i + 1);
    return namespaces.hasOwnProperty(prefix) ? { space: namespaces[prefix], local: name } : name;
  }
  function creatorInherit(name) {
    return function() {
      var document2 = this.ownerDocument, uri = this.namespaceURI;
      return uri === xhtml && document2.documentElement.namespaceURI === xhtml ? document2.createElement(name) : document2.createElementNS(uri, name);
    };
  }
  function creatorFixed(fullname) {
    return function() {
      return this.ownerDocument.createElementNS(fullname.space, fullname.local);
    };
  }
  function creator(name) {
    var fullname = namespace(name);
    return (fullname.local ? creatorFixed : creatorInherit)(fullname);
  }
  function none() {
  }
  function selector(selector2) {
    return selector2 == null ? none : function() {
      return this.querySelector(selector2);
    };
  }
  function selection_select(select2) {
    if (typeof select2 !== "function") select2 = selector(select2);
    for (var groups = this._groups, m2 = groups.length, subgroups = new Array(m2), j = 0; j < m2; ++j) {
      for (var group = groups[j], n = group.length, subgroup = subgroups[j] = new Array(n), node, subnode, i = 0; i < n; ++i) {
        if ((node = group[i]) && (subnode = select2.call(node, node.__data__, i, group))) {
          if ("__data__" in node) subnode.__data__ = node.__data__;
          subgroup[i] = subnode;
        }
      }
    }
    return new Selection(subgroups, this._parents);
  }
  function array(x3) {
    return x3 == null ? [] : Array.isArray(x3) ? x3 : Array.from(x3);
  }
  function empty() {
    return [];
  }
  function selectorAll(selector2) {
    return selector2 == null ? empty : function() {
      return this.querySelectorAll(selector2);
    };
  }
  function arrayAll(select2) {
    return function() {
      return array(select2.apply(this, arguments));
    };
  }
  function selection_selectAll(select2) {
    if (typeof select2 === "function") select2 = arrayAll(select2);
    else select2 = selectorAll(select2);
    for (var groups = this._groups, m2 = groups.length, subgroups = [], parents = [], j = 0; j < m2; ++j) {
      for (var group = groups[j], n = group.length, node, i = 0; i < n; ++i) {
        if (node = group[i]) {
          subgroups.push(select2.call(node, node.__data__, i, group));
          parents.push(node);
        }
      }
    }
    return new Selection(subgroups, parents);
  }
  function matcher(selector2) {
    return function() {
      return this.matches(selector2);
    };
  }
  function childMatcher(selector2) {
    return function(node) {
      return node.matches(selector2);
    };
  }
  var find = Array.prototype.find;
  function childFind(match) {
    return function() {
      return find.call(this.children, match);
    };
  }
  function childFirst() {
    return this.firstElementChild;
  }
  function selection_selectChild(match) {
    return this.select(match == null ? childFirst : childFind(typeof match === "function" ? match : childMatcher(match)));
  }
  var filter = Array.prototype.filter;
  function children() {
    return Array.from(this.children);
  }
  function childrenFilter(match) {
    return function() {
      return filter.call(this.children, match);
    };
  }
  function selection_selectChildren(match) {
    return this.selectAll(match == null ? children : childrenFilter(typeof match === "function" ? match : childMatcher(match)));
  }
  function selection_filter(match) {
    if (typeof match !== "function") match = matcher(match);
    for (var groups = this._groups, m2 = groups.length, subgroups = new Array(m2), j = 0; j < m2; ++j) {
      for (var group = groups[j], n = group.length, subgroup = subgroups[j] = [], node, i = 0; i < n; ++i) {
        if ((node = group[i]) && match.call(node, node.__data__, i, group)) {
          subgroup.push(node);
        }
      }
    }
    return new Selection(subgroups, this._parents);
  }
  function sparse(update) {
    return new Array(update.length);
  }
  function selection_enter() {
    return new Selection(this._enter || this._groups.map(sparse), this._parents);
  }
  function EnterNode(parent, datum2) {
    this.ownerDocument = parent.ownerDocument;
    this.namespaceURI = parent.namespaceURI;
    this._next = null;
    this._parent = parent;
    this.__data__ = datum2;
  }
  EnterNode.prototype = {
    constructor: EnterNode,
    appendChild: function(child) {
      return this._parent.insertBefore(child, this._next);
    },
    insertBefore: function(child, next) {
      return this._parent.insertBefore(child, next);
    },
    querySelector: function(selector2) {
      return this._parent.querySelector(selector2);
    },
    querySelectorAll: function(selector2) {
      return this._parent.querySelectorAll(selector2);
    }
  };
  function constant(x3) {
    return function() {
      return x3;
    };
  }
  function bindIndex(parent, group, enter, update, exit, data) {
    var i = 0, node, groupLength = group.length, dataLength = data.length;
    for (; i < dataLength; ++i) {
      if (node = group[i]) {
        node.__data__ = data[i];
        update[i] = node;
      } else {
        enter[i] = new EnterNode(parent, data[i]);
      }
    }
    for (; i < groupLength; ++i) {
      if (node = group[i]) {
        exit[i] = node;
      }
    }
  }
  function bindKey(parent, group, enter, update, exit, data, key) {
    var i, node, nodeByKeyValue = /* @__PURE__ */ new Map(), groupLength = group.length, dataLength = data.length, keyValues = new Array(groupLength), keyValue;
    for (i = 0; i < groupLength; ++i) {
      if (node = group[i]) {
        keyValues[i] = keyValue = key.call(node, node.__data__, i, group) + "";
        if (nodeByKeyValue.has(keyValue)) {
          exit[i] = node;
        } else {
          nodeByKeyValue.set(keyValue, node);
        }
      }
    }
    for (i = 0; i < dataLength; ++i) {
      keyValue = key.call(parent, data[i], i, data) + "";
      if (node = nodeByKeyValue.get(keyValue)) {
        update[i] = node;
        node.__data__ = data[i];
        nodeByKeyValue.delete(keyValue);
      } else {
        enter[i] = new EnterNode(parent, data[i]);
      }
    }
    for (i = 0; i < groupLength; ++i) {
      if ((node = group[i]) && nodeByKeyValue.get(keyValues[i]) === node) {
        exit[i] = node;
      }
    }
  }
  function datum(node) {
    return node.__data__;
  }
  function selection_data(value2, key) {
    if (!arguments.length) return Array.from(this, datum);
    var bind = key ? bindKey : bindIndex, parents = this._parents, groups = this._groups;
    if (typeof value2 !== "function") value2 = constant(value2);
    for (var m2 = groups.length, update = new Array(m2), enter = new Array(m2), exit = new Array(m2), j = 0; j < m2; ++j) {
      var parent = parents[j], group = groups[j], groupLength = group.length, data = arraylike(value2.call(parent, parent && parent.__data__, j, parents)), dataLength = data.length, enterGroup = enter[j] = new Array(dataLength), updateGroup = update[j] = new Array(dataLength), exitGroup = exit[j] = new Array(groupLength);
      bind(parent, group, enterGroup, updateGroup, exitGroup, data, key);
      for (var i0 = 0, i1 = 0, previous, next; i0 < dataLength; ++i0) {
        if (previous = enterGroup[i0]) {
          if (i0 >= i1) i1 = i0 + 1;
          while (!(next = updateGroup[i1]) && ++i1 < dataLength) ;
          previous._next = next || null;
        }
      }
    }
    update = new Selection(update, parents);
    update._enter = enter;
    update._exit = exit;
    return update;
  }
  function arraylike(data) {
    return typeof data === "object" && "length" in data ? data : Array.from(data);
  }
  function selection_exit() {
    return new Selection(this._exit || this._groups.map(sparse), this._parents);
  }
  function selection_join(onenter, onupdate, onexit) {
    var enter = this.enter(), update = this, exit = this.exit();
    if (typeof onenter === "function") {
      enter = onenter(enter);
      if (enter) enter = enter.selection();
    } else {
      enter = enter.append(onenter + "");
    }
    if (onupdate != null) {
      update = onupdate(update);
      if (update) update = update.selection();
    }
    if (onexit == null) exit.remove();
    else onexit(exit);
    return enter && update ? enter.merge(update).order() : update;
  }
  function selection_merge(context) {
    var selection2 = context.selection ? context.selection() : context;
    for (var groups0 = this._groups, groups1 = selection2._groups, m0 = groups0.length, m1 = groups1.length, m2 = Math.min(m0, m1), merges = new Array(m0), j = 0; j < m2; ++j) {
      for (var group0 = groups0[j], group1 = groups1[j], n = group0.length, merge = merges[j] = new Array(n), node, i = 0; i < n; ++i) {
        if (node = group0[i] || group1[i]) {
          merge[i] = node;
        }
      }
    }
    for (; j < m0; ++j) {
      merges[j] = groups0[j];
    }
    return new Selection(merges, this._parents);
  }
  function selection_order() {
    for (var groups = this._groups, j = -1, m2 = groups.length; ++j < m2; ) {
      for (var group = groups[j], i = group.length - 1, next = group[i], node; --i >= 0; ) {
        if (node = group[i]) {
          if (next && node.compareDocumentPosition(next) ^ 4) next.parentNode.insertBefore(node, next);
          next = node;
        }
      }
    }
    return this;
  }
  function selection_sort(compare) {
    if (!compare) compare = ascending;
    function compareNode(a3, b) {
      return a3 && b ? compare(a3.__data__, b.__data__) : !a3 - !b;
    }
    for (var groups = this._groups, m2 = groups.length, sortgroups = new Array(m2), j = 0; j < m2; ++j) {
      for (var group = groups[j], n = group.length, sortgroup = sortgroups[j] = new Array(n), node, i = 0; i < n; ++i) {
        if (node = group[i]) {
          sortgroup[i] = node;
        }
      }
      sortgroup.sort(compareNode);
    }
    return new Selection(sortgroups, this._parents).order();
  }
  function ascending(a3, b) {
    return a3 < b ? -1 : a3 > b ? 1 : a3 >= b ? 0 : NaN;
  }
  function selection_call() {
    var callback = arguments[0];
    arguments[0] = this;
    callback.apply(null, arguments);
    return this;
  }
  function selection_nodes() {
    return Array.from(this);
  }
  function selection_node() {
    for (var groups = this._groups, j = 0, m2 = groups.length; j < m2; ++j) {
      for (var group = groups[j], i = 0, n = group.length; i < n; ++i) {
        var node = group[i];
        if (node) return node;
      }
    }
    return null;
  }
  function selection_size() {
    let size = 0;
    for (const node of this) ++size;
    return size;
  }
  function selection_empty() {
    return !this.node();
  }
  function selection_each(callback) {
    for (var groups = this._groups, j = 0, m2 = groups.length; j < m2; ++j) {
      for (var group = groups[j], i = 0, n = group.length, node; i < n; ++i) {
        if (node = group[i]) callback.call(node, node.__data__, i, group);
      }
    }
    return this;
  }
  function attrRemove(name) {
    return function() {
      this.removeAttribute(name);
    };
  }
  function attrRemoveNS(fullname) {
    return function() {
      this.removeAttributeNS(fullname.space, fullname.local);
    };
  }
  function attrConstant(name, value2) {
    return function() {
      this.setAttribute(name, value2);
    };
  }
  function attrConstantNS(fullname, value2) {
    return function() {
      this.setAttributeNS(fullname.space, fullname.local, value2);
    };
  }
  function attrFunction(name, value2) {
    return function() {
      var v = value2.apply(this, arguments);
      if (v == null) this.removeAttribute(name);
      else this.setAttribute(name, v);
    };
  }
  function attrFunctionNS(fullname, value2) {
    return function() {
      var v = value2.apply(this, arguments);
      if (v == null) this.removeAttributeNS(fullname.space, fullname.local);
      else this.setAttributeNS(fullname.space, fullname.local, v);
    };
  }
  function selection_attr(name, value2) {
    var fullname = namespace(name);
    if (arguments.length < 2) {
      var node = this.node();
      return fullname.local ? node.getAttributeNS(fullname.space, fullname.local) : node.getAttribute(fullname);
    }
    return this.each((value2 == null ? fullname.local ? attrRemoveNS : attrRemove : typeof value2 === "function" ? fullname.local ? attrFunctionNS : attrFunction : fullname.local ? attrConstantNS : attrConstant)(fullname, value2));
  }
  function defaultView(node) {
    return node.ownerDocument && node.ownerDocument.defaultView || node.document && node || node.defaultView;
  }
  function styleRemove(name) {
    return function() {
      this.style.removeProperty(name);
    };
  }
  function styleConstant(name, value2, priority) {
    return function() {
      this.style.setProperty(name, value2, priority);
    };
  }
  function styleFunction(name, value2, priority) {
    return function() {
      var v = value2.apply(this, arguments);
      if (v == null) this.style.removeProperty(name);
      else this.style.setProperty(name, v, priority);
    };
  }
  function selection_style(name, value2, priority) {
    return arguments.length > 1 ? this.each((value2 == null ? styleRemove : typeof value2 === "function" ? styleFunction : styleConstant)(name, value2, priority == null ? "" : priority)) : styleValue(this.node(), name);
  }
  function styleValue(node, name) {
    return node.style.getPropertyValue(name) || defaultView(node).getComputedStyle(node, null).getPropertyValue(name);
  }
  function propertyRemove(name) {
    return function() {
      delete this[name];
    };
  }
  function propertyConstant(name, value2) {
    return function() {
      this[name] = value2;
    };
  }
  function propertyFunction(name, value2) {
    return function() {
      var v = value2.apply(this, arguments);
      if (v == null) delete this[name];
      else this[name] = v;
    };
  }
  function selection_property(name, value2) {
    return arguments.length > 1 ? this.each((value2 == null ? propertyRemove : typeof value2 === "function" ? propertyFunction : propertyConstant)(name, value2)) : this.node()[name];
  }
  function classArray(string2) {
    return string2.trim().split(/^|\s+/);
  }
  function classList(node) {
    return node.classList || new ClassList(node);
  }
  function ClassList(node) {
    this._node = node;
    this._names = classArray(node.getAttribute("class") || "");
  }
  ClassList.prototype = {
    add: function(name) {
      var i = this._names.indexOf(name);
      if (i < 0) {
        this._names.push(name);
        this._node.setAttribute("class", this._names.join(" "));
      }
    },
    remove: function(name) {
      var i = this._names.indexOf(name);
      if (i >= 0) {
        this._names.splice(i, 1);
        this._node.setAttribute("class", this._names.join(" "));
      }
    },
    contains: function(name) {
      return this._names.indexOf(name) >= 0;
    }
  };
  function classedAdd(node, names) {
    var list = classList(node), i = -1, n = names.length;
    while (++i < n) list.add(names[i]);
  }
  function classedRemove(node, names) {
    var list = classList(node), i = -1, n = names.length;
    while (++i < n) list.remove(names[i]);
  }
  function classedTrue(names) {
    return function() {
      classedAdd(this, names);
    };
  }
  function classedFalse(names) {
    return function() {
      classedRemove(this, names);
    };
  }
  function classedFunction(names, value2) {
    return function() {
      (value2.apply(this, arguments) ? classedAdd : classedRemove)(this, names);
    };
  }
  function selection_classed(name, value2) {
    var names = classArray(name + "");
    if (arguments.length < 2) {
      var list = classList(this.node()), i = -1, n = names.length;
      while (++i < n) if (!list.contains(names[i])) return false;
      return true;
    }
    return this.each((typeof value2 === "function" ? classedFunction : value2 ? classedTrue : classedFalse)(names, value2));
  }
  function textRemove() {
    this.textContent = "";
  }
  function textConstant(value2) {
    return function() {
      this.textContent = value2;
    };
  }
  function textFunction(value2) {
    return function() {
      var v = value2.apply(this, arguments);
      this.textContent = v == null ? "" : v;
    };
  }
  function selection_text(value2) {
    return arguments.length ? this.each(value2 == null ? textRemove : (typeof value2 === "function" ? textFunction : textConstant)(value2)) : this.node().textContent;
  }
  function htmlRemove() {
    this.innerHTML = "";
  }
  function htmlConstant(value2) {
    return function() {
      this.innerHTML = value2;
    };
  }
  function htmlFunction(value2) {
    return function() {
      var v = value2.apply(this, arguments);
      this.innerHTML = v == null ? "" : v;
    };
  }
  function selection_html(value2) {
    return arguments.length ? this.each(value2 == null ? htmlRemove : (typeof value2 === "function" ? htmlFunction : htmlConstant)(value2)) : this.node().innerHTML;
  }
  function raise() {
    if (this.nextSibling) this.parentNode.appendChild(this);
  }
  function selection_raise() {
    return this.each(raise);
  }
  function lower() {
    if (this.previousSibling) this.parentNode.insertBefore(this, this.parentNode.firstChild);
  }
  function selection_lower() {
    return this.each(lower);
  }
  function selection_append(name) {
    var create2 = typeof name === "function" ? name : creator(name);
    return this.select(function() {
      return this.appendChild(create2.apply(this, arguments));
    });
  }
  function constantNull() {
    return null;
  }
  function selection_insert(name, before) {
    var create2 = typeof name === "function" ? name : creator(name), select2 = before == null ? constantNull : typeof before === "function" ? before : selector(before);
    return this.select(function() {
      return this.insertBefore(create2.apply(this, arguments), select2.apply(this, arguments) || null);
    });
  }
  function remove() {
    var parent = this.parentNode;
    if (parent) parent.removeChild(this);
  }
  function selection_remove() {
    return this.each(remove);
  }
  function selection_cloneShallow() {
    var clone = this.cloneNode(false), parent = this.parentNode;
    return parent ? parent.insertBefore(clone, this.nextSibling) : clone;
  }
  function selection_cloneDeep() {
    var clone = this.cloneNode(true), parent = this.parentNode;
    return parent ? parent.insertBefore(clone, this.nextSibling) : clone;
  }
  function selection_clone(deep) {
    return this.select(deep ? selection_cloneDeep : selection_cloneShallow);
  }
  function selection_datum(value2) {
    return arguments.length ? this.property("__data__", value2) : this.node().__data__;
  }
  function contextListener(listener) {
    return function(event) {
      listener.call(this, event, this.__data__);
    };
  }
  function parseTypenames2(typenames) {
    return typenames.trim().split(/^|\s+/).map(function(t) {
      var name = "", i = t.indexOf(".");
      if (i >= 0) name = t.slice(i + 1), t = t.slice(0, i);
      return { type: t, name };
    });
  }
  function onRemove(typename) {
    return function() {
      var on = this.__on;
      if (!on) return;
      for (var j = 0, i = -1, m2 = on.length, o; j < m2; ++j) {
        if (o = on[j], (!typename.type || o.type === typename.type) && o.name === typename.name) {
          this.removeEventListener(o.type, o.listener, o.options);
        } else {
          on[++i] = o;
        }
      }
      if (++i) on.length = i;
      else delete this.__on;
    };
  }
  function onAdd(typename, value2, options) {
    return function() {
      var on = this.__on, o, listener = contextListener(value2);
      if (on) for (var j = 0, m2 = on.length; j < m2; ++j) {
        if ((o = on[j]).type === typename.type && o.name === typename.name) {
          this.removeEventListener(o.type, o.listener, o.options);
          this.addEventListener(o.type, o.listener = listener, o.options = options);
          o.value = value2;
          return;
        }
      }
      this.addEventListener(typename.type, listener, options);
      o = { type: typename.type, name: typename.name, value: value2, listener, options };
      if (!on) this.__on = [o];
      else on.push(o);
    };
  }
  function selection_on(typename, value2, options) {
    var typenames = parseTypenames2(typename + ""), i, n = typenames.length, t;
    if (arguments.length < 2) {
      var on = this.node().__on;
      if (on) for (var j = 0, m2 = on.length, o; j < m2; ++j) {
        for (i = 0, o = on[j]; i < n; ++i) {
          if ((t = typenames[i]).type === o.type && t.name === o.name) {
            return o.value;
          }
        }
      }
      return;
    }
    on = value2 ? onAdd : onRemove;
    for (i = 0; i < n; ++i) this.each(on(typenames[i], value2, options));
    return this;
  }
  function dispatchEvent(node, type, params) {
    var window2 = defaultView(node), event = window2.CustomEvent;
    if (typeof event === "function") {
      event = new event(type, params);
    } else {
      event = window2.document.createEvent("Event");
      if (params) event.initEvent(type, params.bubbles, params.cancelable), event.detail = params.detail;
      else event.initEvent(type, false, false);
    }
    node.dispatchEvent(event);
  }
  function dispatchConstant(type, params) {
    return function() {
      return dispatchEvent(this, type, params);
    };
  }
  function dispatchFunction(type, params) {
    return function() {
      return dispatchEvent(this, type, params.apply(this, arguments));
    };
  }
  function selection_dispatch(type, params) {
    return this.each((typeof params === "function" ? dispatchFunction : dispatchConstant)(type, params));
  }
  function* selection_iterator() {
    for (var groups = this._groups, j = 0, m2 = groups.length; j < m2; ++j) {
      for (var group = groups[j], i = 0, n = group.length, node; i < n; ++i) {
        if (node = group[i]) yield node;
      }
    }
  }
  var root = [null];
  function Selection(groups, parents) {
    this._groups = groups;
    this._parents = parents;
  }
  function selection() {
    return new Selection([[document.documentElement]], root);
  }
  function selection_selection() {
    return this;
  }
  Selection.prototype = selection.prototype = {
    constructor: Selection,
    select: selection_select,
    selectAll: selection_selectAll,
    selectChild: selection_selectChild,
    selectChildren: selection_selectChildren,
    filter: selection_filter,
    data: selection_data,
    enter: selection_enter,
    exit: selection_exit,
    join: selection_join,
    merge: selection_merge,
    selection: selection_selection,
    order: selection_order,
    sort: selection_sort,
    call: selection_call,
    nodes: selection_nodes,
    node: selection_node,
    size: selection_size,
    empty: selection_empty,
    each: selection_each,
    attr: selection_attr,
    style: selection_style,
    property: selection_property,
    classed: selection_classed,
    text: selection_text,
    html: selection_html,
    raise: selection_raise,
    lower: selection_lower,
    append: selection_append,
    insert: selection_insert,
    remove: selection_remove,
    clone: selection_clone,
    datum: selection_datum,
    on: selection_on,
    dispatch: selection_dispatch,
    [Symbol.iterator]: selection_iterator
  };
  function select(selector2) {
    return typeof selector2 === "string" ? new Selection([[document.querySelector(selector2)]], [document.documentElement]) : new Selection([[selector2]], root);
  }
  var nextId = 0;
  function local() {
    return new Local();
  }
  function Local() {
    this._ = "@" + (++nextId).toString(36);
  }
  Local.prototype = local.prototype = {
    constructor: Local,
    get: function(node) {
      var id2 = this._;
      while (!(id2 in node)) if (!(node = node.parentNode)) return;
      return node[id2];
    },
    set: function(node, value2) {
      return node[this._] = value2;
    },
    remove: function(node) {
      return this._ in node && delete node[this._];
    },
    toString: function() {
      return this._;
    }
  };
  function sourceEvent(event) {
    let sourceEvent2;
    while (sourceEvent2 = event.sourceEvent) event = sourceEvent2;
    return event;
  }
  function pointer(event, node) {
    event = sourceEvent(event);
    if (node === void 0) node = event.currentTarget;
    if (node) {
      var svg2 = node.ownerSVGElement || node;
      if (svg2.createSVGPoint) {
        var point2 = svg2.createSVGPoint();
        point2.x = event.clientX, point2.y = event.clientY;
        point2 = point2.matrixTransform(node.getScreenCTM().inverse());
        return [point2.x, point2.y];
      }
      if (node.getBoundingClientRect) {
        var rect = node.getBoundingClientRect();
        return [event.clientX - rect.left - node.clientLeft, event.clientY - rect.top - node.clientTop];
      }
    }
    return [event.pageX, event.pageY];
  }

  // node_modules/.pnpm/d3-drag@3.0.1/node_modules/d3-drag/dist/d3-drag.mjs
  var nonpassive = { passive: false };
  var nonpassivecapture = { capture: true, passive: false };
  function nopropagation(event) {
    event.stopImmediatePropagation();
  }
  function noevent(event) {
    event.preventDefault();
    event.stopImmediatePropagation();
  }
  function nodrag(view) {
    var root2 = view.document.documentElement, selection2 = select(view).on("dragstart.drag", noevent, nonpassivecapture);
    if ("onselectstart" in root2) {
      selection2.on("selectstart.drag", noevent, nonpassivecapture);
    } else {
      root2.__noselect = root2.style.MozUserSelect;
      root2.style.MozUserSelect = "none";
    }
  }
  function yesdrag(view, noclick) {
    var root2 = view.document.documentElement, selection2 = select(view).on("dragstart.drag", null);
    if (noclick) {
      selection2.on("click.drag", noevent, nonpassivecapture);
      setTimeout(function() {
        selection2.on("click.drag", null);
      }, 0);
    }
    if ("onselectstart" in root2) {
      selection2.on("selectstart.drag", null);
    } else {
      root2.style.MozUserSelect = root2.__noselect;
      delete root2.__noselect;
    }
  }
  var constant2 = (x3) => () => x3;
  function DragEvent(type, {
    sourceEvent: sourceEvent2,
    subject,
    target,
    identifier,
    active,
    x: x3,
    y: y3,
    dx,
    dy,
    dispatch: dispatch2
  }) {
    Object.defineProperties(this, {
      type: { value: type, enumerable: true, configurable: true },
      sourceEvent: { value: sourceEvent2, enumerable: true, configurable: true },
      subject: { value: subject, enumerable: true, configurable: true },
      target: { value: target, enumerable: true, configurable: true },
      identifier: { value: identifier, enumerable: true, configurable: true },
      active: { value: active, enumerable: true, configurable: true },
      x: { value: x3, enumerable: true, configurable: true },
      y: { value: y3, enumerable: true, configurable: true },
      dx: { value: dx, enumerable: true, configurable: true },
      dy: { value: dy, enumerable: true, configurable: true },
      _: { value: dispatch2 }
    });
  }
  DragEvent.prototype.on = function() {
    var value2 = this._.on.apply(this._, arguments);
    return value2 === this._ ? this : value2;
  };
  function defaultFilter(event) {
    return !event.ctrlKey && !event.button;
  }
  function defaultContainer() {
    return this.parentNode;
  }
  function defaultSubject(event, d) {
    return d == null ? { x: event.x, y: event.y } : d;
  }
  function defaultTouchable() {
    return navigator.maxTouchPoints || "ontouchstart" in this;
  }
  function drag() {
    var filter2 = defaultFilter, container = defaultContainer, subject = defaultSubject, touchable = defaultTouchable, gestures = {}, listeners = dispatch("start", "drag", "end"), active = 0, mousedownx, mousedowny, mousemoving, touchending, clickDistance2 = 0;
    function drag2(selection2) {
      selection2.on("mousedown.drag", mousedowned).filter(touchable).on("touchstart.drag", touchstarted).on("touchmove.drag", touchmoved, nonpassive).on("touchend.drag touchcancel.drag", touchended).style("touch-action", "none").style("-webkit-tap-highlight-color", "rgba(0,0,0,0)");
    }
    function mousedowned(event, d) {
      if (touchending || !filter2.call(this, event, d)) return;
      var gesture = beforestart(this, container.call(this, event, d), event, d, "mouse");
      if (!gesture) return;
      select(event.view).on("mousemove.drag", mousemoved, nonpassivecapture).on("mouseup.drag", mouseupped, nonpassivecapture);
      nodrag(event.view);
      nopropagation(event);
      mousemoving = false;
      mousedownx = event.clientX;
      mousedowny = event.clientY;
      gesture("start", event);
    }
    function mousemoved(event) {
      noevent(event);
      if (!mousemoving) {
        var dx = event.clientX - mousedownx, dy = event.clientY - mousedowny;
        mousemoving = dx * dx + dy * dy > clickDistance2;
      }
      gestures.mouse("drag", event);
    }
    function mouseupped(event) {
      select(event.view).on("mousemove.drag mouseup.drag", null);
      yesdrag(event.view, mousemoving);
      noevent(event);
      gestures.mouse("end", event);
    }
    function touchstarted(event, d) {
      if (!filter2.call(this, event, d)) return;
      var touches = event.changedTouches, c2 = container.call(this, event, d), n = touches.length, i, gesture;
      for (i = 0; i < n; ++i) {
        if (gesture = beforestart(this, c2, event, d, touches[i].identifier, touches[i])) {
          nopropagation(event);
          gesture("start", event, touches[i]);
        }
      }
    }
    function touchmoved(event) {
      var touches = event.changedTouches, n = touches.length, i, gesture;
      for (i = 0; i < n; ++i) {
        if (gesture = gestures[touches[i].identifier]) {
          noevent(event);
          gesture("drag", event, touches[i]);
        }
      }
    }
    function touchended(event) {
      var touches = event.changedTouches, n = touches.length, i, gesture;
      if (touchending) clearTimeout(touchending);
      touchending = setTimeout(function() {
        touchending = null;
      }, 500);
      for (i = 0; i < n; ++i) {
        if (gesture = gestures[touches[i].identifier]) {
          nopropagation(event);
          gesture("end", event, touches[i]);
        }
      }
    }
    function beforestart(that, container2, event, d, identifier, touch) {
      var dispatch2 = listeners.copy(), p = pointer(touch || event, container2), dx, dy, s2;
      if ((s2 = subject.call(that, new DragEvent("beforestart", {
        sourceEvent: event,
        target: drag2,
        identifier,
        active,
        x: p[0],
        y: p[1],
        dx: 0,
        dy: 0,
        dispatch: dispatch2
      }), d)) == null) return;
      dx = s2.x - p[0] || 0;
      dy = s2.y - p[1] || 0;
      return function gesture(type, event2, touch2) {
        var p0 = p, n;
        switch (type) {
          case "start":
            gestures[identifier] = gesture, n = active++;
            break;
          case "end":
            delete gestures[identifier], --active;
          // falls through
          case "drag":
            p = pointer(touch2 || event2, container2), n = active;
            break;
        }
        dispatch2.call(
          type,
          that,
          new DragEvent(type, {
            sourceEvent: event2,
            subject: s2,
            target: drag2,
            identifier,
            active: n,
            x: p[0] + dx,
            y: p[1] + dy,
            dx: p[0] - p0[0],
            dy: p[1] - p0[1],
            dispatch: dispatch2
          }),
          d
        );
      };
    }
    drag2.filter = function(_) {
      return arguments.length ? (filter2 = typeof _ === "function" ? _ : constant2(!!_), drag2) : filter2;
    };
    drag2.container = function(_) {
      return arguments.length ? (container = typeof _ === "function" ? _ : constant2(_), drag2) : container;
    };
    drag2.subject = function(_) {
      return arguments.length ? (subject = typeof _ === "function" ? _ : constant2(_), drag2) : subject;
    };
    drag2.touchable = function(_) {
      return arguments.length ? (touchable = typeof _ === "function" ? _ : constant2(!!_), drag2) : touchable;
    };
    drag2.on = function() {
      var value2 = listeners.on.apply(listeners, arguments);
      return value2 === listeners ? drag2 : value2;
    };
    drag2.clickDistance = function(_) {
      return arguments.length ? (clickDistance2 = (_ = +_) * _, drag2) : Math.sqrt(clickDistance2);
    };
    return drag2;
  }

  // node_modules/.pnpm/d3-ease@3.0.2/node_modules/d3-ease/dist/d3-ease.mjs
  function cubicOut(t) {
    return --t * t * t + 1;
  }
  function cubicInOut(t) {
    return ((t *= 2) <= 1 ? t * t * t : (t -= 2) * t * t + 2) / 2;
  }
  var exponent = 3;
  var polyIn = (function custom(e) {
    e = +e;
    function polyIn2(t) {
      return Math.pow(t, e);
    }
    polyIn2.exponent = custom;
    return polyIn2;
  })(exponent);
  var polyOut = (function custom2(e) {
    e = +e;
    function polyOut2(t) {
      return 1 - Math.pow(1 - t, e);
    }
    polyOut2.exponent = custom2;
    return polyOut2;
  })(exponent);
  var polyInOut = (function custom3(e) {
    e = +e;
    function polyInOut2(t) {
      return ((t *= 2) <= 1 ? Math.pow(t, e) : 2 - Math.pow(2 - t, e)) / 2;
    }
    polyInOut2.exponent = custom3;
    return polyInOut2;
  })(exponent);
  var pi = Math.PI;
  var halfPi = pi / 2;
  function tpmt(x3) {
    return (Math.pow(2, -10 * x3) - 9765625e-10) * 1.0009775171065494;
  }
  var b1 = 4 / 11;
  var b2 = 6 / 11;
  var b3 = 8 / 11;
  var b4 = 3 / 4;
  var b5 = 9 / 11;
  var b6 = 10 / 11;
  var b7 = 15 / 16;
  var b8 = 21 / 22;
  var b9 = 63 / 64;
  var b0 = 1 / b1 / b1;
  var overshoot = 1.70158;
  var backIn = (function custom4(s2) {
    s2 = +s2;
    function backIn2(t) {
      return (t = +t) * t * (s2 * (t - 1) + t);
    }
    backIn2.overshoot = custom4;
    return backIn2;
  })(overshoot);
  var backOut = (function custom5(s2) {
    s2 = +s2;
    function backOut2(t) {
      return --t * t * ((t + 1) * s2 + t) + 1;
    }
    backOut2.overshoot = custom5;
    return backOut2;
  })(overshoot);
  var backInOut = (function custom6(s2) {
    s2 = +s2;
    function backInOut2(t) {
      return ((t *= 2) < 1 ? t * t * ((s2 + 1) * t - s2) : (t -= 2) * t * ((s2 + 1) * t + s2) + 2) / 2;
    }
    backInOut2.overshoot = custom6;
    return backInOut2;
  })(overshoot);
  var tau = 2 * Math.PI;
  var amplitude = 1;
  var period = 0.3;
  var elasticIn = (function custom7(a3, p) {
    var s2 = Math.asin(1 / (a3 = Math.max(1, a3))) * (p /= tau);
    function elasticIn2(t) {
      return a3 * tpmt(- --t) * Math.sin((s2 - t) / p);
    }
    elasticIn2.amplitude = function(a4) {
      return custom7(a4, p * tau);
    };
    elasticIn2.period = function(p2) {
      return custom7(a3, p2);
    };
    return elasticIn2;
  })(amplitude, period);
  var elasticOut = (function custom8(a3, p) {
    var s2 = Math.asin(1 / (a3 = Math.max(1, a3))) * (p /= tau);
    function elasticOut2(t) {
      return 1 - a3 * tpmt(t = +t) * Math.sin((t + s2) / p);
    }
    elasticOut2.amplitude = function(a4) {
      return custom8(a4, p * tau);
    };
    elasticOut2.period = function(p2) {
      return custom8(a3, p2);
    };
    return elasticOut2;
  })(amplitude, period);
  var elasticInOut = (function custom9(a3, p) {
    var s2 = Math.asin(1 / (a3 = Math.max(1, a3))) * (p /= tau);
    function elasticInOut2(t) {
      return ((t = t * 2 - 1) < 0 ? a3 * tpmt(-t) * Math.sin((s2 - t) / p) : 2 - a3 * tpmt(t) * Math.sin((s2 + t) / p)) / 2;
    }
    elasticInOut2.amplitude = function(a4) {
      return custom9(a4, p * tau);
    };
    elasticInOut2.period = function(p2) {
      return custom9(a3, p2);
    };
    return elasticInOut2;
  })(amplitude, period);

  // node_modules/.pnpm/d3-quadtree@3.0.2/node_modules/d3-quadtree/dist/d3-quadtree.mjs
  function tree_add(d) {
    const x3 = +this._x.call(null, d), y3 = +this._y.call(null, d);
    return add(this.cover(x3, y3), x3, y3, d);
  }
  function add(tree, x3, y3, d) {
    if (isNaN(x3) || isNaN(y3)) return tree;
    var parent, node = tree._root, leaf = { data: d }, x0 = tree._x0, y0 = tree._y0, x1 = tree._x1, y1 = tree._y1, xm, ym, xp, yp, right, bottom, i, j;
    if (!node) return tree._root = leaf, tree;
    while (node.length) {
      if (right = x3 >= (xm = (x0 + x1) / 2)) x0 = xm;
      else x1 = xm;
      if (bottom = y3 >= (ym = (y0 + y1) / 2)) y0 = ym;
      else y1 = ym;
      if (parent = node, !(node = node[i = bottom << 1 | right])) return parent[i] = leaf, tree;
    }
    xp = +tree._x.call(null, node.data);
    yp = +tree._y.call(null, node.data);
    if (x3 === xp && y3 === yp) return leaf.next = node, parent ? parent[i] = leaf : tree._root = leaf, tree;
    do {
      parent = parent ? parent[i] = new Array(4) : tree._root = new Array(4);
      if (right = x3 >= (xm = (x0 + x1) / 2)) x0 = xm;
      else x1 = xm;
      if (bottom = y3 >= (ym = (y0 + y1) / 2)) y0 = ym;
      else y1 = ym;
    } while ((i = bottom << 1 | right) === (j = (yp >= ym) << 1 | xp >= xm));
    return parent[j] = node, parent[i] = leaf, tree;
  }
  function addAll(data) {
    if (!Array.isArray(data)) data = Array.from(data);
    const n = data.length;
    const xz = new Float64Array(n);
    const yz = new Float64Array(n);
    let x0 = Infinity, y0 = x0, x1 = -x0, y1 = x1;
    for (let i = 0, d, x3, y3; i < n; ++i) {
      if (isNaN(x3 = +this._x.call(null, d = data[i])) || isNaN(y3 = +this._y.call(null, d))) {
        xz[i] = NaN;
        continue;
      }
      xz[i] = x3;
      yz[i] = y3;
      if (x3 < x0) x0 = x3;
      if (x3 > x1) x1 = x3;
      if (y3 < y0) y0 = y3;
      if (y3 > y1) y1 = y3;
    }
    if (x0 > x1 || y0 > y1) return this;
    this.cover(x0, y0).cover(x1, y1);
    for (let i = 0; i < n; ++i) {
      add(this, xz[i], yz[i], data[i]);
    }
    return this;
  }
  function tree_cover(x3, y3) {
    if (isNaN(x3 = +x3) || isNaN(y3 = +y3)) return this;
    var x0 = this._x0, y0 = this._y0, x1 = this._x1, y1 = this._y1;
    if (isNaN(x0)) {
      x1 = (x0 = Math.floor(x3)) + 1;
      y1 = (y0 = Math.floor(y3)) + 1;
    } else {
      var z = x1 - x0 || 1, node = this._root, parent, i;
      while (x0 > x3 || x3 >= x1 || y0 > y3 || y3 >= y1) {
        i = (y3 < y0) << 1 | x3 < x0;
        parent = new Array(4), parent[i] = node, node = parent, z *= 2;
        switch (i) {
          case 0:
            x1 = x0 + z, y1 = y0 + z;
            break;
          case 1:
            x0 = x1 - z, y1 = y0 + z;
            break;
          case 2:
            x1 = x0 + z, y0 = y1 - z;
            break;
          case 3:
            x0 = x1 - z, y0 = y1 - z;
            break;
        }
      }
      if (this._root && this._root.length) this._root = node;
    }
    this._x0 = x0;
    this._y0 = y0;
    this._x1 = x1;
    this._y1 = y1;
    return this;
  }
  function tree_data() {
    var data = [];
    this.visit(function(node) {
      if (!node.length) do
        data.push(node.data);
      while (node = node.next);
    });
    return data;
  }
  function tree_extent(_) {
    return arguments.length ? this.cover(+_[0][0], +_[0][1]).cover(+_[1][0], +_[1][1]) : isNaN(this._x0) ? void 0 : [[this._x0, this._y0], [this._x1, this._y1]];
  }
  function Quad(node, x0, y0, x1, y1) {
    this.node = node;
    this.x0 = x0;
    this.y0 = y0;
    this.x1 = x1;
    this.y1 = y1;
  }
  function tree_find(x3, y3, radius) {
    var data, x0 = this._x0, y0 = this._y0, x1, y1, x22, y22, x32 = this._x1, y32 = this._y1, quads = [], node = this._root, q, i;
    if (node) quads.push(new Quad(node, x0, y0, x32, y32));
    if (radius == null) radius = Infinity;
    else {
      x0 = x3 - radius, y0 = y3 - radius;
      x32 = x3 + radius, y32 = y3 + radius;
      radius *= radius;
    }
    while (q = quads.pop()) {
      if (!(node = q.node) || (x1 = q.x0) > x32 || (y1 = q.y0) > y32 || (x22 = q.x1) < x0 || (y22 = q.y1) < y0) continue;
      if (node.length) {
        var xm = (x1 + x22) / 2, ym = (y1 + y22) / 2;
        quads.push(
          new Quad(node[3], xm, ym, x22, y22),
          new Quad(node[2], x1, ym, xm, y22),
          new Quad(node[1], xm, y1, x22, ym),
          new Quad(node[0], x1, y1, xm, ym)
        );
        if (i = (y3 >= ym) << 1 | x3 >= xm) {
          q = quads[quads.length - 1];
          quads[quads.length - 1] = quads[quads.length - 1 - i];
          quads[quads.length - 1 - i] = q;
        }
      } else {
        var dx = x3 - +this._x.call(null, node.data), dy = y3 - +this._y.call(null, node.data), d2 = dx * dx + dy * dy;
        if (d2 < radius) {
          var d = Math.sqrt(radius = d2);
          x0 = x3 - d, y0 = y3 - d;
          x32 = x3 + d, y32 = y3 + d;
          data = node.data;
        }
      }
    }
    return data;
  }
  function tree_remove(d) {
    if (isNaN(x3 = +this._x.call(null, d)) || isNaN(y3 = +this._y.call(null, d))) return this;
    var parent, node = this._root, retainer, previous, next, x0 = this._x0, y0 = this._y0, x1 = this._x1, y1 = this._y1, x3, y3, xm, ym, right, bottom, i, j;
    if (!node) return this;
    if (node.length) while (true) {
      if (right = x3 >= (xm = (x0 + x1) / 2)) x0 = xm;
      else x1 = xm;
      if (bottom = y3 >= (ym = (y0 + y1) / 2)) y0 = ym;
      else y1 = ym;
      if (!(parent = node, node = node[i = bottom << 1 | right])) return this;
      if (!node.length) break;
      if (parent[i + 1 & 3] || parent[i + 2 & 3] || parent[i + 3 & 3]) retainer = parent, j = i;
    }
    while (node.data !== d) if (!(previous = node, node = node.next)) return this;
    if (next = node.next) delete node.next;
    if (previous) return next ? previous.next = next : delete previous.next, this;
    if (!parent) return this._root = next, this;
    next ? parent[i] = next : delete parent[i];
    if ((node = parent[0] || parent[1] || parent[2] || parent[3]) && node === (parent[3] || parent[2] || parent[1] || parent[0]) && !node.length) {
      if (retainer) retainer[j] = node;
      else this._root = node;
    }
    return this;
  }
  function removeAll(data) {
    for (var i = 0, n = data.length; i < n; ++i) this.remove(data[i]);
    return this;
  }
  function tree_root() {
    return this._root;
  }
  function tree_size() {
    var size = 0;
    this.visit(function(node) {
      if (!node.length) do
        ++size;
      while (node = node.next);
    });
    return size;
  }
  function tree_visit(callback) {
    var quads = [], q, node = this._root, child, x0, y0, x1, y1;
    if (node) quads.push(new Quad(node, this._x0, this._y0, this._x1, this._y1));
    while (q = quads.pop()) {
      if (!callback(node = q.node, x0 = q.x0, y0 = q.y0, x1 = q.x1, y1 = q.y1) && node.length) {
        var xm = (x0 + x1) / 2, ym = (y0 + y1) / 2;
        if (child = node[3]) quads.push(new Quad(child, xm, ym, x1, y1));
        if (child = node[2]) quads.push(new Quad(child, x0, ym, xm, y1));
        if (child = node[1]) quads.push(new Quad(child, xm, y0, x1, ym));
        if (child = node[0]) quads.push(new Quad(child, x0, y0, xm, ym));
      }
    }
    return this;
  }
  function tree_visitAfter(callback) {
    var quads = [], next = [], q;
    if (this._root) quads.push(new Quad(this._root, this._x0, this._y0, this._x1, this._y1));
    while (q = quads.pop()) {
      var node = q.node;
      if (node.length) {
        var child, x0 = q.x0, y0 = q.y0, x1 = q.x1, y1 = q.y1, xm = (x0 + x1) / 2, ym = (y0 + y1) / 2;
        if (child = node[0]) quads.push(new Quad(child, x0, y0, xm, ym));
        if (child = node[1]) quads.push(new Quad(child, xm, y0, x1, ym));
        if (child = node[2]) quads.push(new Quad(child, x0, ym, xm, y1));
        if (child = node[3]) quads.push(new Quad(child, xm, ym, x1, y1));
      }
      next.push(q);
    }
    while (q = next.pop()) {
      callback(q.node, q.x0, q.y0, q.x1, q.y1);
    }
    return this;
  }
  function defaultX(d) {
    return d[0];
  }
  function tree_x(_) {
    return arguments.length ? (this._x = _, this) : this._x;
  }
  function defaultY(d) {
    return d[1];
  }
  function tree_y(_) {
    return arguments.length ? (this._y = _, this) : this._y;
  }
  function quadtree(nodes2, x3, y3) {
    var tree = new Quadtree(x3 == null ? defaultX : x3, y3 == null ? defaultY : y3, NaN, NaN, NaN, NaN);
    return nodes2 == null ? tree : tree.addAll(nodes2);
  }
  function Quadtree(x3, y3, x0, y0, x1, y1) {
    this._x = x3;
    this._y = y3;
    this._x0 = x0;
    this._y0 = y0;
    this._x1 = x1;
    this._y1 = y1;
    this._root = void 0;
  }
  function leaf_copy(leaf) {
    var copy = { data: leaf.data }, next = copy;
    while (leaf = leaf.next) next = next.next = { data: leaf.data };
    return copy;
  }
  var treeProto = quadtree.prototype = Quadtree.prototype;
  treeProto.copy = function() {
    var copy = new Quadtree(this._x, this._y, this._x0, this._y0, this._x1, this._y1), node = this._root, nodes2, child;
    if (!node) return copy;
    if (!node.length) return copy._root = leaf_copy(node), copy;
    nodes2 = [{ source: node, target: copy._root = new Array(4) }];
    while (node = nodes2.pop()) {
      for (var i = 0; i < 4; ++i) {
        if (child = node.source[i]) {
          if (child.length) nodes2.push({ source: child, target: node.target[i] = new Array(4) });
          else node.target[i] = leaf_copy(child);
        }
      }
    }
    return copy;
  };
  treeProto.add = tree_add;
  treeProto.addAll = addAll;
  treeProto.cover = tree_cover;
  treeProto.data = tree_data;
  treeProto.extent = tree_extent;
  treeProto.find = tree_find;
  treeProto.remove = tree_remove;
  treeProto.removeAll = removeAll;
  treeProto.root = tree_root;
  treeProto.size = tree_size;
  treeProto.visit = tree_visit;
  treeProto.visitAfter = tree_visitAfter;
  treeProto.x = tree_x;
  treeProto.y = tree_y;

  // node_modules/.pnpm/d3-timer@3.0.2/node_modules/d3-timer/dist/d3-timer.mjs
  var frame = 0;
  var timeout$1 = 0;
  var interval$1 = 0;
  var pokeDelay = 1e3;
  var taskHead;
  var taskTail;
  var clockLast = 0;
  var clockNow = 0;
  var clockSkew = 0;
  var clock = typeof performance === "object" && performance.now ? performance : Date;
  var setFrame = typeof window === "object" && window.requestAnimationFrame ? window.requestAnimationFrame.bind(window) : function(f) {
    setTimeout(f, 17);
  };
  function now() {
    return clockNow || (setFrame(clearNow), clockNow = clock.now() + clockSkew);
  }
  function clearNow() {
    clockNow = 0;
  }
  function Timer() {
    this._call = this._time = this._next = null;
  }
  Timer.prototype = timer.prototype = {
    constructor: Timer,
    restart: function(callback, delay, time) {
      if (typeof callback !== "function") throw new TypeError("callback is not a function");
      time = (time == null ? now() : +time) + (delay == null ? 0 : +delay);
      if (!this._next && taskTail !== this) {
        if (taskTail) taskTail._next = this;
        else taskHead = this;
        taskTail = this;
      }
      this._call = callback;
      this._time = time;
      sleep();
    },
    stop: function() {
      if (this._call) {
        this._call = null;
        this._time = Infinity;
        sleep();
      }
    }
  };
  function timer(callback, delay, time) {
    var t = new Timer();
    t.restart(callback, delay, time);
    return t;
  }
  function timerFlush() {
    now();
    ++frame;
    var t = taskHead, e;
    while (t) {
      if ((e = clockNow - t._time) >= 0) t._call.call(void 0, e);
      t = t._next;
    }
    --frame;
  }
  function wake() {
    clockNow = (clockLast = clock.now()) + clockSkew;
    frame = timeout$1 = 0;
    try {
      timerFlush();
    } finally {
      frame = 0;
      nap();
      clockNow = 0;
    }
  }
  function poke() {
    var now2 = clock.now(), delay = now2 - clockLast;
    if (delay > pokeDelay) clockSkew -= delay, clockLast = now2;
  }
  function nap() {
    var t02, t12 = taskHead, t22, time = Infinity;
    while (t12) {
      if (t12._call) {
        if (time > t12._time) time = t12._time;
        t02 = t12, t12 = t12._next;
      } else {
        t22 = t12._next, t12._next = null;
        t12 = t02 ? t02._next = t22 : taskHead = t22;
      }
    }
    taskTail = t02;
    sleep(time);
  }
  function sleep(time) {
    if (frame) return;
    if (timeout$1) timeout$1 = clearTimeout(timeout$1);
    var delay = time - clockNow;
    if (delay > 24) {
      if (time < Infinity) timeout$1 = setTimeout(wake, Math.ceil(time - clock.now() - clockSkew) + 1);
      if (interval$1) interval$1 = clearInterval(interval$1);
    } else {
      if (!interval$1) clockLast = clock.now(), interval$1 = setInterval(poke, pokeDelay);
      frame = 1, setFrame(wake);
    }
  }
  function timeout(callback, delay, time) {
    var t = new Timer();
    delay = delay == null ? 0 : +delay;
    t.restart((elapsed) => {
      t.stop();
      callback(elapsed + delay);
    }, delay, time);
    return t;
  }

  // node_modules/.pnpm/d3-force@3.0.1/node_modules/d3-force/dist/d3-force.mjs
  function center(x3, y3) {
    var nodes2, strength = 1;
    if (x3 == null) x3 = 0;
    if (y3 == null) y3 = 0;
    function force() {
      var i, n = nodes2.length, node, sx = 0, sy = 0;
      for (i = 0; i < n; ++i) {
        node = nodes2[i], sx += node.x, sy += node.y;
      }
      for (sx = (sx / n - x3) * strength, sy = (sy / n - y3) * strength, i = 0; i < n; ++i) {
        node = nodes2[i], node.x -= sx, node.y -= sy;
      }
    }
    force.initialize = function(_) {
      nodes2 = _;
    };
    force.x = function(_) {
      return arguments.length ? (x3 = +_, force) : x3;
    };
    force.y = function(_) {
      return arguments.length ? (y3 = +_, force) : y3;
    };
    force.strength = function(_) {
      return arguments.length ? (strength = +_, force) : strength;
    };
    return force;
  }
  function constant3(x3) {
    return function() {
      return x3;
    };
  }
  function jiggle(random) {
    return (random() - 0.5) * 1e-6;
  }
  function x$2(d) {
    return d.x + d.vx;
  }
  function y$2(d) {
    return d.y + d.vy;
  }
  function collide(radius) {
    var nodes2, radii, random, strength = 1, iterations = 1;
    if (typeof radius !== "function") radius = constant3(radius == null ? 1 : +radius);
    function force() {
      var i, n = nodes2.length, tree, node, xi, yi, ri, ri2;
      for (var k2 = 0; k2 < iterations; ++k2) {
        tree = quadtree(nodes2, x$2, y$2).visitAfter(prepare);
        for (i = 0; i < n; ++i) {
          node = nodes2[i];
          ri = radii[node.index], ri2 = ri * ri;
          xi = node.x + node.vx;
          yi = node.y + node.vy;
          tree.visit(apply);
        }
      }
      function apply(quad, x0, y0, x1, y1) {
        var data = quad.data, rj = quad.r, r = ri + rj;
        if (data) {
          if (data.index > node.index) {
            var x3 = xi - data.x - data.vx, y3 = yi - data.y - data.vy, l = x3 * x3 + y3 * y3;
            if (l < r * r) {
              if (x3 === 0) x3 = jiggle(random), l += x3 * x3;
              if (y3 === 0) y3 = jiggle(random), l += y3 * y3;
              l = (r - (l = Math.sqrt(l))) / l * strength;
              node.vx += (x3 *= l) * (r = (rj *= rj) / (ri2 + rj));
              node.vy += (y3 *= l) * r;
              data.vx -= x3 * (r = 1 - r);
              data.vy -= y3 * r;
            }
          }
          return;
        }
        return x0 > xi + r || x1 < xi - r || y0 > yi + r || y1 < yi - r;
      }
    }
    function prepare(quad) {
      if (quad.data) return quad.r = radii[quad.data.index];
      for (var i = quad.r = 0; i < 4; ++i) {
        if (quad[i] && quad[i].r > quad.r) {
          quad.r = quad[i].r;
        }
      }
    }
    function initialize() {
      if (!nodes2) return;
      var i, n = nodes2.length, node;
      radii = new Array(n);
      for (i = 0; i < n; ++i) node = nodes2[i], radii[node.index] = +radius(node, i, nodes2);
    }
    force.initialize = function(_nodes, _random) {
      nodes2 = _nodes;
      random = _random;
      initialize();
    };
    force.iterations = function(_) {
      return arguments.length ? (iterations = +_, force) : iterations;
    };
    force.strength = function(_) {
      return arguments.length ? (strength = +_, force) : strength;
    };
    force.radius = function(_) {
      return arguments.length ? (radius = typeof _ === "function" ? _ : constant3(+_), initialize(), force) : radius;
    };
    return force;
  }
  function index(d) {
    return d.index;
  }
  function find2(nodeById, nodeId) {
    var node = nodeById.get(nodeId);
    if (!node) throw new Error("node not found: " + nodeId);
    return node;
  }
  function link(links2) {
    var id2 = index, strength = defaultStrength, strengths, distance = constant3(30), distances, nodes2, count, bias, random, iterations = 1;
    if (links2 == null) links2 = [];
    function defaultStrength(link2) {
      return 1 / Math.min(count[link2.source.index], count[link2.target.index]);
    }
    function force(alpha) {
      for (var k2 = 0, n = links2.length; k2 < iterations; ++k2) {
        for (var i = 0, link2, source, target, x3, y3, l, b; i < n; ++i) {
          link2 = links2[i], source = link2.source, target = link2.target;
          x3 = target.x + target.vx - source.x - source.vx || jiggle(random);
          y3 = target.y + target.vy - source.y - source.vy || jiggle(random);
          l = Math.sqrt(x3 * x3 + y3 * y3);
          l = (l - distances[i]) / l * alpha * strengths[i];
          x3 *= l, y3 *= l;
          target.vx -= x3 * (b = bias[i]);
          target.vy -= y3 * b;
          source.vx += x3 * (b = 1 - b);
          source.vy += y3 * b;
        }
      }
    }
    function initialize() {
      if (!nodes2) return;
      var i, n = nodes2.length, m2 = links2.length, nodeById = new Map(nodes2.map((d, i2) => [id2(d, i2, nodes2), d])), link2;
      for (i = 0, count = new Array(n); i < m2; ++i) {
        link2 = links2[i], link2.index = i;
        if (typeof link2.source !== "object") link2.source = find2(nodeById, link2.source);
        if (typeof link2.target !== "object") link2.target = find2(nodeById, link2.target);
        count[link2.source.index] = (count[link2.source.index] || 0) + 1;
        count[link2.target.index] = (count[link2.target.index] || 0) + 1;
      }
      for (i = 0, bias = new Array(m2); i < m2; ++i) {
        link2 = links2[i], bias[i] = count[link2.source.index] / (count[link2.source.index] + count[link2.target.index]);
      }
      strengths = new Array(m2), initializeStrength();
      distances = new Array(m2), initializeDistance();
    }
    function initializeStrength() {
      if (!nodes2) return;
      for (var i = 0, n = links2.length; i < n; ++i) {
        strengths[i] = +strength(links2[i], i, links2);
      }
    }
    function initializeDistance() {
      if (!nodes2) return;
      for (var i = 0, n = links2.length; i < n; ++i) {
        distances[i] = +distance(links2[i], i, links2);
      }
    }
    force.initialize = function(_nodes, _random) {
      nodes2 = _nodes;
      random = _random;
      initialize();
    };
    force.links = function(_) {
      return arguments.length ? (links2 = _, initialize(), force) : links2;
    };
    force.id = function(_) {
      return arguments.length ? (id2 = _, force) : id2;
    };
    force.iterations = function(_) {
      return arguments.length ? (iterations = +_, force) : iterations;
    };
    force.strength = function(_) {
      return arguments.length ? (strength = typeof _ === "function" ? _ : constant3(+_), initializeStrength(), force) : strength;
    };
    force.distance = function(_) {
      return arguments.length ? (distance = typeof _ === "function" ? _ : constant3(+_), initializeDistance(), force) : distance;
    };
    return force;
  }
  var a = 1664525;
  var c = 1013904223;
  var m = 4294967296;
  function lcg() {
    let s2 = 1;
    return () => (s2 = (a * s2 + c) % m) / m;
  }
  function x$1(d) {
    return d.x;
  }
  function y$1(d) {
    return d.y;
  }
  var initialRadius = 10;
  var initialAngle = Math.PI * (3 - Math.sqrt(5));
  function simulation(nodes2) {
    var simulation3, alpha = 1, alphaMin = 1e-3, alphaDecay = 1 - Math.pow(alphaMin, 1 / 300), alphaTarget = 0, velocityDecay = 0.6, forces = /* @__PURE__ */ new Map(), stepper = timer(step), event = dispatch("tick", "end"), random = lcg();
    if (nodes2 == null) nodes2 = [];
    function step() {
      tick();
      event.call("tick", simulation3);
      if (alpha < alphaMin) {
        stepper.stop();
        event.call("end", simulation3);
      }
    }
    function tick(iterations) {
      var i, n = nodes2.length, node;
      if (iterations === void 0) iterations = 1;
      for (var k2 = 0; k2 < iterations; ++k2) {
        alpha += (alphaTarget - alpha) * alphaDecay;
        forces.forEach(function(force) {
          force(alpha);
        });
        for (i = 0; i < n; ++i) {
          node = nodes2[i];
          if (node.fx == null) node.x += node.vx *= velocityDecay;
          else node.x = node.fx, node.vx = 0;
          if (node.fy == null) node.y += node.vy *= velocityDecay;
          else node.y = node.fy, node.vy = 0;
        }
      }
      return simulation3;
    }
    function initializeNodes() {
      for (var i = 0, n = nodes2.length, node; i < n; ++i) {
        node = nodes2[i], node.index = i;
        if (node.fx != null) node.x = node.fx;
        if (node.fy != null) node.y = node.fy;
        if (isNaN(node.x) || isNaN(node.y)) {
          var radius = initialRadius * Math.sqrt(0.5 + i), angle = i * initialAngle;
          node.x = radius * Math.cos(angle);
          node.y = radius * Math.sin(angle);
        }
        if (isNaN(node.vx) || isNaN(node.vy)) {
          node.vx = node.vy = 0;
        }
      }
    }
    function initializeForce(force) {
      if (force.initialize) force.initialize(nodes2, random);
      return force;
    }
    initializeNodes();
    return simulation3 = {
      tick,
      restart: function() {
        return stepper.restart(step), simulation3;
      },
      stop: function() {
        return stepper.stop(), simulation3;
      },
      nodes: function(_) {
        return arguments.length ? (nodes2 = _, initializeNodes(), forces.forEach(initializeForce), simulation3) : nodes2;
      },
      alpha: function(_) {
        return arguments.length ? (alpha = +_, simulation3) : alpha;
      },
      alphaMin: function(_) {
        return arguments.length ? (alphaMin = +_, simulation3) : alphaMin;
      },
      alphaDecay: function(_) {
        return arguments.length ? (alphaDecay = +_, simulation3) : +alphaDecay;
      },
      alphaTarget: function(_) {
        return arguments.length ? (alphaTarget = +_, simulation3) : alphaTarget;
      },
      velocityDecay: function(_) {
        return arguments.length ? (velocityDecay = 1 - _, simulation3) : 1 - velocityDecay;
      },
      randomSource: function(_) {
        return arguments.length ? (random = _, forces.forEach(initializeForce), simulation3) : random;
      },
      force: function(name, _) {
        return arguments.length > 1 ? (_ == null ? forces.delete(name) : forces.set(name, initializeForce(_)), simulation3) : forces.get(name);
      },
      find: function(x3, y3, radius) {
        var i = 0, n = nodes2.length, dx, dy, d2, node, closest;
        if (radius == null) radius = Infinity;
        else radius *= radius;
        for (i = 0; i < n; ++i) {
          node = nodes2[i];
          dx = x3 - node.x;
          dy = y3 - node.y;
          d2 = dx * dx + dy * dy;
          if (d2 < radius) closest = node, radius = d2;
        }
        return closest;
      },
      on: function(name, _) {
        return arguments.length > 1 ? (event.on(name, _), simulation3) : event.on(name);
      }
    };
  }
  function manyBody() {
    var nodes2, node, random, alpha, strength = constant3(-30), strengths, distanceMin2 = 1, distanceMax2 = Infinity, theta2 = 0.81;
    function force(_) {
      var i, n = nodes2.length, tree = quadtree(nodes2, x$1, y$1).visitAfter(accumulate);
      for (alpha = _, i = 0; i < n; ++i) node = nodes2[i], tree.visit(apply);
    }
    function initialize() {
      if (!nodes2) return;
      var i, n = nodes2.length, node2;
      strengths = new Array(n);
      for (i = 0; i < n; ++i) node2 = nodes2[i], strengths[node2.index] = +strength(node2, i, nodes2);
    }
    function accumulate(quad) {
      var strength2 = 0, q, c2, weight = 0, x3, y3, i;
      if (quad.length) {
        for (x3 = y3 = i = 0; i < 4; ++i) {
          if ((q = quad[i]) && (c2 = Math.abs(q.value))) {
            strength2 += q.value, weight += c2, x3 += c2 * q.x, y3 += c2 * q.y;
          }
        }
        quad.x = x3 / weight;
        quad.y = y3 / weight;
      } else {
        q = quad;
        q.x = q.data.x;
        q.y = q.data.y;
        do
          strength2 += strengths[q.data.index];
        while (q = q.next);
      }
      quad.value = strength2;
    }
    function apply(quad, x1, _, x22) {
      if (!quad.value) return true;
      var x3 = quad.x - node.x, y3 = quad.y - node.y, w = x22 - x1, l = x3 * x3 + y3 * y3;
      if (w * w / theta2 < l) {
        if (l < distanceMax2) {
          if (x3 === 0) x3 = jiggle(random), l += x3 * x3;
          if (y3 === 0) y3 = jiggle(random), l += y3 * y3;
          if (l < distanceMin2) l = Math.sqrt(distanceMin2 * l);
          node.vx += x3 * quad.value * alpha / l;
          node.vy += y3 * quad.value * alpha / l;
        }
        return true;
      } else if (quad.length || l >= distanceMax2) return;
      if (quad.data !== node || quad.next) {
        if (x3 === 0) x3 = jiggle(random), l += x3 * x3;
        if (y3 === 0) y3 = jiggle(random), l += y3 * y3;
        if (l < distanceMin2) l = Math.sqrt(distanceMin2 * l);
      }
      do
        if (quad.data !== node) {
          w = strengths[quad.data.index] * alpha / l;
          node.vx += x3 * w;
          node.vy += y3 * w;
        }
      while (quad = quad.next);
    }
    force.initialize = function(_nodes, _random) {
      nodes2 = _nodes;
      random = _random;
      initialize();
    };
    force.strength = function(_) {
      return arguments.length ? (strength = typeof _ === "function" ? _ : constant3(+_), initialize(), force) : strength;
    };
    force.distanceMin = function(_) {
      return arguments.length ? (distanceMin2 = _ * _, force) : Math.sqrt(distanceMin2);
    };
    force.distanceMax = function(_) {
      return arguments.length ? (distanceMax2 = _ * _, force) : Math.sqrt(distanceMax2);
    };
    force.theta = function(_) {
      return arguments.length ? (theta2 = _ * _, force) : Math.sqrt(theta2);
    };
    return force;
  }
  function x(x3) {
    var strength = constant3(0.1), nodes2, strengths, xz;
    if (typeof x3 !== "function") x3 = constant3(x3 == null ? 0 : +x3);
    function force(alpha) {
      for (var i = 0, n = nodes2.length, node; i < n; ++i) {
        node = nodes2[i], node.vx += (xz[i] - node.x) * strengths[i] * alpha;
      }
    }
    function initialize() {
      if (!nodes2) return;
      var i, n = nodes2.length;
      strengths = new Array(n);
      xz = new Array(n);
      for (i = 0; i < n; ++i) {
        strengths[i] = isNaN(xz[i] = +x3(nodes2[i], i, nodes2)) ? 0 : +strength(nodes2[i], i, nodes2);
      }
    }
    force.initialize = function(_) {
      nodes2 = _;
      initialize();
    };
    force.strength = function(_) {
      return arguments.length ? (strength = typeof _ === "function" ? _ : constant3(+_), initialize(), force) : strength;
    };
    force.x = function(_) {
      return arguments.length ? (x3 = typeof _ === "function" ? _ : constant3(+_), initialize(), force) : x3;
    };
    return force;
  }
  function y(y3) {
    var strength = constant3(0.1), nodes2, strengths, yz;
    if (typeof y3 !== "function") y3 = constant3(y3 == null ? 0 : +y3);
    function force(alpha) {
      for (var i = 0, n = nodes2.length, node; i < n; ++i) {
        node = nodes2[i], node.vy += (yz[i] - node.y) * strengths[i] * alpha;
      }
    }
    function initialize() {
      if (!nodes2) return;
      var i, n = nodes2.length;
      strengths = new Array(n);
      yz = new Array(n);
      for (i = 0; i < n; ++i) {
        strengths[i] = isNaN(yz[i] = +y3(nodes2[i], i, nodes2)) ? 0 : +strength(nodes2[i], i, nodes2);
      }
    }
    force.initialize = function(_) {
      nodes2 = _;
      initialize();
    };
    force.strength = function(_) {
      return arguments.length ? (strength = typeof _ === "function" ? _ : constant3(+_), initialize(), force) : strength;
    };
    force.y = function(_) {
      return arguments.length ? (y3 = typeof _ === "function" ? _ : constant3(+_), initialize(), force) : y3;
    };
    return force;
  }

  // node_modules/.pnpm/d3-color@3.1.1/node_modules/d3-color/dist/d3-color.mjs
  function define(constructor, factory, prototype) {
    constructor.prototype = factory.prototype = prototype;
    prototype.constructor = constructor;
  }
  function extend(parent, definition) {
    var prototype = Object.create(parent.prototype);
    for (var key in definition) prototype[key] = definition[key];
    return prototype;
  }
  function Color() {
  }
  var darker = 0.7;
  var brighter = 1 / darker;
  var reI = "\\s*([+-]?\\d+)\\s*";
  var reN = "\\s*([+-]?(?:\\d*\\.)?\\d+(?:[eE][+-]?\\d+)?)\\s*";
  var reP = "\\s*([+-]?(?:\\d*\\.)?\\d+(?:[eE][+-]?\\d+)?)%\\s*";
  var reHex = /^#([0-9a-f]{3,8})$/;
  var reRgbInteger = new RegExp(`^rgb\\(${reI},${reI},${reI}\\)$`);
  var reRgbPercent = new RegExp(`^rgb\\(${reP},${reP},${reP}\\)$`);
  var reRgbaInteger = new RegExp(`^rgba\\(${reI},${reI},${reI},${reN}\\)$`);
  var reRgbaPercent = new RegExp(`^rgba\\(${reP},${reP},${reP},${reN}\\)$`);
  var reHslPercent = new RegExp(`^hsl\\(${reN},${reP},${reP}\\)$`);
  var reHslaPercent = new RegExp(`^hsla\\(${reN},${reP},${reP},${reN}\\)$`);
  var named = {
    aliceblue: 15792383,
    antiquewhite: 16444375,
    aqua: 65535,
    aquamarine: 8388564,
    azure: 15794175,
    beige: 16119260,
    bisque: 16770244,
    black: 0,
    blanchedalmond: 16772045,
    blue: 255,
    blueviolet: 9055202,
    brown: 10824234,
    burlywood: 14596231,
    cadetblue: 6266528,
    chartreuse: 8388352,
    chocolate: 13789470,
    coral: 16744272,
    cornflowerblue: 6591981,
    cornsilk: 16775388,
    crimson: 14423100,
    cyan: 65535,
    darkblue: 139,
    darkcyan: 35723,
    darkgoldenrod: 12092939,
    darkgray: 11119017,
    darkgreen: 25600,
    darkgrey: 11119017,
    darkkhaki: 12433259,
    darkmagenta: 9109643,
    darkolivegreen: 5597999,
    darkorange: 16747520,
    darkorchid: 10040012,
    darkred: 9109504,
    darksalmon: 15308410,
    darkseagreen: 9419919,
    darkslateblue: 4734347,
    darkslategray: 3100495,
    darkslategrey: 3100495,
    darkturquoise: 52945,
    darkviolet: 9699539,
    deeppink: 16716947,
    deepskyblue: 49151,
    dimgray: 6908265,
    dimgrey: 6908265,
    dodgerblue: 2003199,
    firebrick: 11674146,
    floralwhite: 16775920,
    forestgreen: 2263842,
    fuchsia: 16711935,
    gainsboro: 14474460,
    ghostwhite: 16316671,
    gold: 16766720,
    goldenrod: 14329120,
    gray: 8421504,
    green: 32768,
    greenyellow: 11403055,
    grey: 8421504,
    honeydew: 15794160,
    hotpink: 16738740,
    indianred: 13458524,
    indigo: 4915330,
    ivory: 16777200,
    khaki: 15787660,
    lavender: 15132410,
    lavenderblush: 16773365,
    lawngreen: 8190976,
    lemonchiffon: 16775885,
    lightblue: 11393254,
    lightcoral: 15761536,
    lightcyan: 14745599,
    lightgoldenrodyellow: 16448210,
    lightgray: 13882323,
    lightgreen: 9498256,
    lightgrey: 13882323,
    lightpink: 16758465,
    lightsalmon: 16752762,
    lightseagreen: 2142890,
    lightskyblue: 8900346,
    lightslategray: 7833753,
    lightslategrey: 7833753,
    lightsteelblue: 11584734,
    lightyellow: 16777184,
    lime: 65280,
    limegreen: 3329330,
    linen: 16445670,
    magenta: 16711935,
    maroon: 8388608,
    mediumaquamarine: 6737322,
    mediumblue: 205,
    mediumorchid: 12211667,
    mediumpurple: 9662683,
    mediumseagreen: 3978097,
    mediumslateblue: 8087790,
    mediumspringgreen: 64154,
    mediumturquoise: 4772300,
    mediumvioletred: 13047173,
    midnightblue: 1644912,
    mintcream: 16121850,
    mistyrose: 16770273,
    moccasin: 16770229,
    navajowhite: 16768685,
    navy: 128,
    oldlace: 16643558,
    olive: 8421376,
    olivedrab: 7048739,
    orange: 16753920,
    orangered: 16729344,
    orchid: 14315734,
    palegoldenrod: 15657130,
    palegreen: 10025880,
    paleturquoise: 11529966,
    palevioletred: 14381203,
    papayawhip: 16773077,
    peachpuff: 16767673,
    peru: 13468991,
    pink: 16761035,
    plum: 14524637,
    powderblue: 11591910,
    purple: 8388736,
    rebeccapurple: 6697881,
    red: 16711680,
    rosybrown: 12357519,
    royalblue: 4286945,
    saddlebrown: 9127187,
    salmon: 16416882,
    sandybrown: 16032864,
    seagreen: 3050327,
    seashell: 16774638,
    sienna: 10506797,
    silver: 12632256,
    skyblue: 8900331,
    slateblue: 6970061,
    slategray: 7372944,
    slategrey: 7372944,
    snow: 16775930,
    springgreen: 65407,
    steelblue: 4620980,
    tan: 13808780,
    teal: 32896,
    thistle: 14204888,
    tomato: 16737095,
    turquoise: 4251856,
    violet: 15631086,
    wheat: 16113331,
    white: 16777215,
    whitesmoke: 16119285,
    yellow: 16776960,
    yellowgreen: 10145074
  };
  define(Color, color, {
    copy(channels) {
      return Object.assign(new this.constructor(), this, channels);
    },
    displayable() {
      return this.rgb().displayable();
    },
    hex: color_formatHex,
    // Deprecated! Use color.formatHex.
    formatHex: color_formatHex,
    formatHex8: color_formatHex8,
    formatHsl: color_formatHsl,
    formatRgb: color_formatRgb,
    toString: color_formatRgb
  });
  function color_formatHex() {
    return this.rgb().formatHex();
  }
  function color_formatHex8() {
    return this.rgb().formatHex8();
  }
  function color_formatHsl() {
    return hslConvert(this).formatHsl();
  }
  function color_formatRgb() {
    return this.rgb().formatRgb();
  }
  function color(format2) {
    var m2, l;
    format2 = (format2 + "").trim().toLowerCase();
    return (m2 = reHex.exec(format2)) ? (l = m2[1].length, m2 = parseInt(m2[1], 16), l === 6 ? rgbn(m2) : l === 3 ? new Rgb(m2 >> 8 & 15 | m2 >> 4 & 240, m2 >> 4 & 15 | m2 & 240, (m2 & 15) << 4 | m2 & 15, 1) : l === 8 ? rgba(m2 >> 24 & 255, m2 >> 16 & 255, m2 >> 8 & 255, (m2 & 255) / 255) : l === 4 ? rgba(m2 >> 12 & 15 | m2 >> 8 & 240, m2 >> 8 & 15 | m2 >> 4 & 240, m2 >> 4 & 15 | m2 & 240, ((m2 & 15) << 4 | m2 & 15) / 255) : null) : (m2 = reRgbInteger.exec(format2)) ? new Rgb(m2[1], m2[2], m2[3], 1) : (m2 = reRgbPercent.exec(format2)) ? new Rgb(m2[1] * 255 / 100, m2[2] * 255 / 100, m2[3] * 255 / 100, 1) : (m2 = reRgbaInteger.exec(format2)) ? rgba(m2[1], m2[2], m2[3], m2[4]) : (m2 = reRgbaPercent.exec(format2)) ? rgba(m2[1] * 255 / 100, m2[2] * 255 / 100, m2[3] * 255 / 100, m2[4]) : (m2 = reHslPercent.exec(format2)) ? hsla(m2[1], m2[2] / 100, m2[3] / 100, 1) : (m2 = reHslaPercent.exec(format2)) ? hsla(m2[1], m2[2] / 100, m2[3] / 100, m2[4]) : named.hasOwnProperty(format2) ? rgbn(named[format2]) : format2 === "transparent" ? new Rgb(NaN, NaN, NaN, 0) : null;
  }
  function rgbn(n) {
    return new Rgb(n >> 16 & 255, n >> 8 & 255, n & 255, 1);
  }
  function rgba(r, g2, b, a3) {
    if (a3 <= 0) r = g2 = b = NaN;
    return new Rgb(r, g2, b, a3);
  }
  function rgbConvert(o) {
    if (!(o instanceof Color)) o = color(o);
    if (!o) return new Rgb();
    o = o.rgb();
    return new Rgb(o.r, o.g, o.b, o.opacity);
  }
  function rgb(r, g2, b, opacity) {
    return arguments.length === 1 ? rgbConvert(r) : new Rgb(r, g2, b, opacity == null ? 1 : opacity);
  }
  function Rgb(r, g2, b, opacity) {
    this.r = +r;
    this.g = +g2;
    this.b = +b;
    this.opacity = +opacity;
  }
  define(Rgb, rgb, extend(Color, {
    brighter(k2) {
      k2 = k2 == null ? brighter : Math.pow(brighter, k2);
      return new Rgb(this.r * k2, this.g * k2, this.b * k2, this.opacity);
    },
    darker(k2) {
      k2 = k2 == null ? darker : Math.pow(darker, k2);
      return new Rgb(this.r * k2, this.g * k2, this.b * k2, this.opacity);
    },
    rgb() {
      return this;
    },
    clamp() {
      return new Rgb(clampi(this.r), clampi(this.g), clampi(this.b), clampa(this.opacity));
    },
    displayable() {
      return -0.5 <= this.r && this.r < 255.5 && (-0.5 <= this.g && this.g < 255.5) && (-0.5 <= this.b && this.b < 255.5) && (0 <= this.opacity && this.opacity <= 1);
    },
    hex: rgb_formatHex,
    // Deprecated! Use color.formatHex.
    formatHex: rgb_formatHex,
    formatHex8: rgb_formatHex8,
    formatRgb: rgb_formatRgb,
    toString: rgb_formatRgb
  }));
  function rgb_formatHex() {
    return `#${hex(this.r)}${hex(this.g)}${hex(this.b)}`;
  }
  function rgb_formatHex8() {
    return `#${hex(this.r)}${hex(this.g)}${hex(this.b)}${hex((isNaN(this.opacity) ? 1 : this.opacity) * 255)}`;
  }
  function rgb_formatRgb() {
    const a3 = clampa(this.opacity);
    return `${a3 === 1 ? "rgb(" : "rgba("}${clampi(this.r)}, ${clampi(this.g)}, ${clampi(this.b)}${a3 === 1 ? ")" : `, ${a3})`}`;
  }
  function clampa(opacity) {
    return isNaN(opacity) ? 1 : Math.max(0, Math.min(1, opacity));
  }
  function clampi(value2) {
    return Math.max(0, Math.min(255, Math.round(value2) || 0));
  }
  function hex(value2) {
    value2 = clampi(value2);
    return (value2 < 16 ? "0" : "") + value2.toString(16);
  }
  function hsla(h, s2, l, a3) {
    if (a3 <= 0) h = s2 = l = NaN;
    else if (l <= 0 || l >= 1) h = s2 = NaN;
    else if (s2 <= 0) h = NaN;
    return new Hsl(h, s2, l, a3);
  }
  function hslConvert(o) {
    if (o instanceof Hsl) return new Hsl(o.h, o.s, o.l, o.opacity);
    if (!(o instanceof Color)) o = color(o);
    if (!o) return new Hsl();
    if (o instanceof Hsl) return o;
    o = o.rgb();
    var r = o.r / 255, g2 = o.g / 255, b = o.b / 255, min = Math.min(r, g2, b), max = Math.max(r, g2, b), h = NaN, s2 = max - min, l = (max + min) / 2;
    if (s2) {
      if (r === max) h = (g2 - b) / s2 + (g2 < b) * 6;
      else if (g2 === max) h = (b - r) / s2 + 2;
      else h = (r - g2) / s2 + 4;
      s2 /= l < 0.5 ? max + min : 2 - max - min;
      h *= 60;
    } else {
      s2 = l > 0 && l < 1 ? 0 : h;
    }
    return new Hsl(h, s2, l, o.opacity);
  }
  function hsl(h, s2, l, opacity) {
    return arguments.length === 1 ? hslConvert(h) : new Hsl(h, s2, l, opacity == null ? 1 : opacity);
  }
  function Hsl(h, s2, l, opacity) {
    this.h = +h;
    this.s = +s2;
    this.l = +l;
    this.opacity = +opacity;
  }
  define(Hsl, hsl, extend(Color, {
    brighter(k2) {
      k2 = k2 == null ? brighter : Math.pow(brighter, k2);
      return new Hsl(this.h, this.s, this.l * k2, this.opacity);
    },
    darker(k2) {
      k2 = k2 == null ? darker : Math.pow(darker, k2);
      return new Hsl(this.h, this.s, this.l * k2, this.opacity);
    },
    rgb() {
      var h = this.h % 360 + (this.h < 0) * 360, s2 = isNaN(h) || isNaN(this.s) ? 0 : this.s, l = this.l, m2 = l + (l < 0.5 ? l : 1 - l) * s2, m1 = 2 * l - m2;
      return new Rgb(
        hsl2rgb(h >= 240 ? h - 240 : h + 120, m1, m2),
        hsl2rgb(h, m1, m2),
        hsl2rgb(h < 120 ? h + 240 : h - 120, m1, m2),
        this.opacity
      );
    },
    clamp() {
      return new Hsl(clamph(this.h), clampt(this.s), clampt(this.l), clampa(this.opacity));
    },
    displayable() {
      return (0 <= this.s && this.s <= 1 || isNaN(this.s)) && (0 <= this.l && this.l <= 1) && (0 <= this.opacity && this.opacity <= 1);
    },
    formatHsl() {
      const a3 = clampa(this.opacity);
      return `${a3 === 1 ? "hsl(" : "hsla("}${clamph(this.h)}, ${clampt(this.s) * 100}%, ${clampt(this.l) * 100}%${a3 === 1 ? ")" : `, ${a3})`}`;
    }
  }));
  function clamph(value2) {
    value2 = (value2 || 0) % 360;
    return value2 < 0 ? value2 + 360 : value2;
  }
  function clampt(value2) {
    return Math.max(0, Math.min(1, value2 || 0));
  }
  function hsl2rgb(h, m1, m2) {
    return (h < 60 ? m1 + (m2 - m1) * h / 60 : h < 180 ? m2 : h < 240 ? m1 + (m2 - m1) * (240 - h) / 60 : m1) * 255;
  }
  var radians = Math.PI / 180;
  var degrees = 180 / Math.PI;
  var K = 18;
  var Xn = 0.96422;
  var Yn = 1;
  var Zn = 0.82521;
  var t0 = 4 / 29;
  var t1 = 6 / 29;
  var t2 = 3 * t1 * t1;
  var t3 = t1 * t1 * t1;
  function labConvert(o) {
    if (o instanceof Lab) return new Lab(o.l, o.a, o.b, o.opacity);
    if (o instanceof Hcl) return hcl2lab(o);
    if (!(o instanceof Rgb)) o = rgbConvert(o);
    var r = rgb2lrgb(o.r), g2 = rgb2lrgb(o.g), b = rgb2lrgb(o.b), y3 = xyz2lab((0.2225045 * r + 0.7168786 * g2 + 0.0606169 * b) / Yn), x3, z;
    if (r === g2 && g2 === b) x3 = z = y3;
    else {
      x3 = xyz2lab((0.4360747 * r + 0.3850649 * g2 + 0.1430804 * b) / Xn);
      z = xyz2lab((0.0139322 * r + 0.0971045 * g2 + 0.7141733 * b) / Zn);
    }
    return new Lab(116 * y3 - 16, 500 * (x3 - y3), 200 * (y3 - z), o.opacity);
  }
  function lab(l, a3, b, opacity) {
    return arguments.length === 1 ? labConvert(l) : new Lab(l, a3, b, opacity == null ? 1 : opacity);
  }
  function Lab(l, a3, b, opacity) {
    this.l = +l;
    this.a = +a3;
    this.b = +b;
    this.opacity = +opacity;
  }
  define(Lab, lab, extend(Color, {
    brighter(k2) {
      return new Lab(this.l + K * (k2 == null ? 1 : k2), this.a, this.b, this.opacity);
    },
    darker(k2) {
      return new Lab(this.l - K * (k2 == null ? 1 : k2), this.a, this.b, this.opacity);
    },
    rgb() {
      var y3 = (this.l + 16) / 116, x3 = isNaN(this.a) ? y3 : y3 + this.a / 500, z = isNaN(this.b) ? y3 : y3 - this.b / 200;
      x3 = Xn * lab2xyz(x3);
      y3 = Yn * lab2xyz(y3);
      z = Zn * lab2xyz(z);
      return new Rgb(
        lrgb2rgb(3.1338561 * x3 - 1.6168667 * y3 - 0.4906146 * z),
        lrgb2rgb(-0.9787684 * x3 + 1.9161415 * y3 + 0.033454 * z),
        lrgb2rgb(0.0719453 * x3 - 0.2289914 * y3 + 1.4052427 * z),
        this.opacity
      );
    }
  }));
  function xyz2lab(t) {
    return t > t3 ? Math.pow(t, 1 / 3) : t / t2 + t0;
  }
  function lab2xyz(t) {
    return t > t1 ? t * t * t : t2 * (t - t0);
  }
  function lrgb2rgb(x3) {
    return 255 * (x3 <= 31308e-7 ? 12.92 * x3 : 1.055 * Math.pow(x3, 1 / 2.4) - 0.055);
  }
  function rgb2lrgb(x3) {
    return (x3 /= 255) <= 0.04045 ? x3 / 12.92 : Math.pow((x3 + 0.055) / 1.055, 2.4);
  }
  function hclConvert(o) {
    if (o instanceof Hcl) return new Hcl(o.h, o.c, o.l, o.opacity);
    if (!(o instanceof Lab)) o = labConvert(o);
    if (o.a === 0 && o.b === 0) return new Hcl(NaN, 0 < o.l && o.l < 100 ? 0 : NaN, o.l, o.opacity);
    var h = Math.atan2(o.b, o.a) * degrees;
    return new Hcl(h < 0 ? h + 360 : h, Math.sqrt(o.a * o.a + o.b * o.b), o.l, o.opacity);
  }
  function hcl(h, c2, l, opacity) {
    return arguments.length === 1 ? hclConvert(h) : new Hcl(h, c2, l, opacity == null ? 1 : opacity);
  }
  function Hcl(h, c2, l, opacity) {
    this.h = +h;
    this.c = +c2;
    this.l = +l;
    this.opacity = +opacity;
  }
  function hcl2lab(o) {
    if (isNaN(o.h)) return new Lab(o.l, 0, 0, o.opacity);
    var h = o.h * radians;
    return new Lab(o.l, Math.cos(h) * o.c, Math.sin(h) * o.c, o.opacity);
  }
  define(Hcl, hcl, extend(Color, {
    brighter(k2) {
      return new Hcl(this.h, this.c, this.l + K * (k2 == null ? 1 : k2), this.opacity);
    },
    darker(k2) {
      return new Hcl(this.h, this.c, this.l - K * (k2 == null ? 1 : k2), this.opacity);
    },
    rgb() {
      return hcl2lab(this).rgb();
    }
  }));
  var A = -0.14861;
  var B = 1.78277;
  var C = -0.29227;
  var D = -0.90649;
  var E = 1.97294;
  var ED = E * D;
  var EB = E * B;
  var BC_DA = B * C - D * A;
  function cubehelixConvert(o) {
    if (o instanceof Cubehelix) return new Cubehelix(o.h, o.s, o.l, o.opacity);
    if (!(o instanceof Rgb)) o = rgbConvert(o);
    var r = o.r / 255, g2 = o.g / 255, b = o.b / 255, l = (BC_DA * b + ED * r - EB * g2) / (BC_DA + ED - EB), bl = b - l, k2 = (E * (g2 - l) - C * bl) / D, s2 = Math.sqrt(k2 * k2 + bl * bl) / (E * l * (1 - l)), h = s2 ? Math.atan2(k2, bl) * degrees - 120 : NaN;
    return new Cubehelix(h < 0 ? h + 360 : h, s2, l, o.opacity);
  }
  function cubehelix(h, s2, l, opacity) {
    return arguments.length === 1 ? cubehelixConvert(h) : new Cubehelix(h, s2, l, opacity == null ? 1 : opacity);
  }
  function Cubehelix(h, s2, l, opacity) {
    this.h = +h;
    this.s = +s2;
    this.l = +l;
    this.opacity = +opacity;
  }
  define(Cubehelix, cubehelix, extend(Color, {
    brighter(k2) {
      k2 = k2 == null ? brighter : Math.pow(brighter, k2);
      return new Cubehelix(this.h, this.s, this.l * k2, this.opacity);
    },
    darker(k2) {
      k2 = k2 == null ? darker : Math.pow(darker, k2);
      return new Cubehelix(this.h, this.s, this.l * k2, this.opacity);
    },
    rgb() {
      var h = isNaN(this.h) ? 0 : (this.h + 120) * radians, l = +this.l, a3 = isNaN(this.s) ? 0 : this.s * l * (1 - l), cosh2 = Math.cos(h), sinh2 = Math.sin(h);
      return new Rgb(
        255 * (l + a3 * (A * cosh2 + B * sinh2)),
        255 * (l + a3 * (C * cosh2 + D * sinh2)),
        255 * (l + a3 * (E * cosh2)),
        this.opacity
      );
    }
  }));

  // node_modules/.pnpm/d3-interpolate@3.0.2/node_modules/d3-interpolate/dist/d3-interpolate.mjs
  function basis(t12, v0, v1, v2, v3) {
    var t22 = t12 * t12, t32 = t22 * t12;
    return ((1 - 3 * t12 + 3 * t22 - t32) * v0 + (4 - 6 * t22 + 3 * t32) * v1 + (1 + 3 * t12 + 3 * t22 - 3 * t32) * v2 + t32 * v3) / 6;
  }
  function basis$1(values) {
    var n = values.length - 1;
    return function(t) {
      var i = t <= 0 ? t = 0 : t >= 1 ? (t = 1, n - 1) : Math.floor(t * n), v1 = values[i], v2 = values[i + 1], v0 = i > 0 ? values[i - 1] : 2 * v1 - v2, v3 = i < n - 1 ? values[i + 2] : 2 * v2 - v1;
      return basis((t - i / n) * n, v0, v1, v2, v3);
    };
  }
  function basisClosed(values) {
    var n = values.length;
    return function(t) {
      var i = Math.floor(((t %= 1) < 0 ? ++t : t) * n), v0 = values[(i + n - 1) % n], v1 = values[i % n], v2 = values[(i + 1) % n], v3 = values[(i + 2) % n];
      return basis((t - i / n) * n, v0, v1, v2, v3);
    };
  }
  var constant4 = (x3) => () => x3;
  function linear(a3, d) {
    return function(t) {
      return a3 + t * d;
    };
  }
  function exponential(a3, b, y3) {
    return a3 = Math.pow(a3, y3), b = Math.pow(b, y3) - a3, y3 = 1 / y3, function(t) {
      return Math.pow(a3 + t * b, y3);
    };
  }
  function hue$1(a3, b) {
    var d = b - a3;
    return d ? linear(a3, d > 180 || d < -180 ? d - 360 * Math.round(d / 360) : d) : constant4(isNaN(a3) ? b : a3);
  }
  function gamma(y3) {
    return (y3 = +y3) === 1 ? nogamma : function(a3, b) {
      return b - a3 ? exponential(a3, b, y3) : constant4(isNaN(a3) ? b : a3);
    };
  }
  function nogamma(a3, b) {
    var d = b - a3;
    return d ? linear(a3, d) : constant4(isNaN(a3) ? b : a3);
  }
  var rgb2 = (function rgbGamma(y3) {
    var color2 = gamma(y3);
    function rgb3(start2, end) {
      var r = color2((start2 = rgb(start2)).r, (end = rgb(end)).r), g2 = color2(start2.g, end.g), b = color2(start2.b, end.b), opacity = nogamma(start2.opacity, end.opacity);
      return function(t) {
        start2.r = r(t);
        start2.g = g2(t);
        start2.b = b(t);
        start2.opacity = opacity(t);
        return start2 + "";
      };
    }
    rgb3.gamma = rgbGamma;
    return rgb3;
  })(1);
  function rgbSpline(spline) {
    return function(colors) {
      var n = colors.length, r = new Array(n), g2 = new Array(n), b = new Array(n), i, color2;
      for (i = 0; i < n; ++i) {
        color2 = rgb(colors[i]);
        r[i] = color2.r || 0;
        g2[i] = color2.g || 0;
        b[i] = color2.b || 0;
      }
      r = spline(r);
      g2 = spline(g2);
      b = spline(b);
      color2.opacity = 1;
      return function(t) {
        color2.r = r(t);
        color2.g = g2(t);
        color2.b = b(t);
        return color2 + "";
      };
    };
  }
  var rgbBasis = rgbSpline(basis$1);
  var rgbBasisClosed = rgbSpline(basisClosed);
  function numberArray(a3, b) {
    if (!b) b = [];
    var n = a3 ? Math.min(b.length, a3.length) : 0, c2 = b.slice(), i;
    return function(t) {
      for (i = 0; i < n; ++i) c2[i] = a3[i] * (1 - t) + b[i] * t;
      return c2;
    };
  }
  function isNumberArray(x3) {
    return ArrayBuffer.isView(x3) && !(x3 instanceof DataView);
  }
  function genericArray(a3, b) {
    var nb = b ? b.length : 0, na = a3 ? Math.min(nb, a3.length) : 0, x3 = new Array(na), c2 = new Array(nb), i;
    for (i = 0; i < na; ++i) x3[i] = value(a3[i], b[i]);
    for (; i < nb; ++i) c2[i] = b[i];
    return function(t) {
      for (i = 0; i < na; ++i) c2[i] = x3[i](t);
      return c2;
    };
  }
  function date(a3, b) {
    var d = /* @__PURE__ */ new Date();
    return a3 = +a3, b = +b, function(t) {
      return d.setTime(a3 * (1 - t) + b * t), d;
    };
  }
  function number(a3, b) {
    return a3 = +a3, b = +b, function(t) {
      return a3 * (1 - t) + b * t;
    };
  }
  function object(a3, b) {
    var i = {}, c2 = {}, k2;
    if (a3 === null || typeof a3 !== "object") a3 = {};
    if (b === null || typeof b !== "object") b = {};
    for (k2 in b) {
      if (k2 in a3) {
        i[k2] = value(a3[k2], b[k2]);
      } else {
        c2[k2] = b[k2];
      }
    }
    return function(t) {
      for (k2 in i) c2[k2] = i[k2](t);
      return c2;
    };
  }
  var reA = /[-+]?(?:\d+\.?\d*|\.?\d+)(?:[eE][-+]?\d+)?/g;
  var reB = new RegExp(reA.source, "g");
  function zero(b) {
    return function() {
      return b;
    };
  }
  function one(b) {
    return function(t) {
      return b(t) + "";
    };
  }
  function string(a3, b) {
    var bi = reA.lastIndex = reB.lastIndex = 0, am, bm, bs, i = -1, s2 = [], q = [];
    a3 = a3 + "", b = b + "";
    while ((am = reA.exec(a3)) && (bm = reB.exec(b))) {
      if ((bs = bm.index) > bi) {
        bs = b.slice(bi, bs);
        if (s2[i]) s2[i] += bs;
        else s2[++i] = bs;
      }
      if ((am = am[0]) === (bm = bm[0])) {
        if (s2[i]) s2[i] += bm;
        else s2[++i] = bm;
      } else {
        s2[++i] = null;
        q.push({ i, x: number(am, bm) });
      }
      bi = reB.lastIndex;
    }
    if (bi < b.length) {
      bs = b.slice(bi);
      if (s2[i]) s2[i] += bs;
      else s2[++i] = bs;
    }
    return s2.length < 2 ? q[0] ? one(q[0].x) : zero(b) : (b = q.length, function(t) {
      for (var i2 = 0, o; i2 < b; ++i2) s2[(o = q[i2]).i] = o.x(t);
      return s2.join("");
    });
  }
  function value(a3, b) {
    var t = typeof b, c2;
    return b == null || t === "boolean" ? constant4(b) : (t === "number" ? number : t === "string" ? (c2 = color(b)) ? (b = c2, rgb2) : string : b instanceof color ? rgb2 : b instanceof Date ? date : isNumberArray(b) ? numberArray : Array.isArray(b) ? genericArray : typeof b.valueOf !== "function" && typeof b.toString !== "function" || isNaN(b) ? object : number)(a3, b);
  }
  function round(a3, b) {
    return a3 = +a3, b = +b, function(t) {
      return Math.round(a3 * (1 - t) + b * t);
    };
  }
  var degrees2 = 180 / Math.PI;
  var identity = {
    translateX: 0,
    translateY: 0,
    rotate: 0,
    skewX: 0,
    scaleX: 1,
    scaleY: 1
  };
  function decompose(a3, b, c2, d, e, f) {
    var scaleX, scaleY, skewX;
    if (scaleX = Math.sqrt(a3 * a3 + b * b)) a3 /= scaleX, b /= scaleX;
    if (skewX = a3 * c2 + b * d) c2 -= a3 * skewX, d -= b * skewX;
    if (scaleY = Math.sqrt(c2 * c2 + d * d)) c2 /= scaleY, d /= scaleY, skewX /= scaleY;
    if (a3 * d < b * c2) a3 = -a3, b = -b, skewX = -skewX, scaleX = -scaleX;
    return {
      translateX: e,
      translateY: f,
      rotate: Math.atan2(b, a3) * degrees2,
      skewX: Math.atan(skewX) * degrees2,
      scaleX,
      scaleY
    };
  }
  var svgNode;
  function parseCss(value2) {
    const m2 = new (typeof DOMMatrix === "function" ? DOMMatrix : WebKitCSSMatrix)(value2 + "");
    return m2.isIdentity ? identity : decompose(m2.a, m2.b, m2.c, m2.d, m2.e, m2.f);
  }
  function parseSvg(value2) {
    if (value2 == null) return identity;
    if (!svgNode) svgNode = document.createElementNS("http://www.w3.org/2000/svg", "g");
    svgNode.setAttribute("transform", value2);
    if (!(value2 = svgNode.transform.baseVal.consolidate())) return identity;
    value2 = value2.matrix;
    return decompose(value2.a, value2.b, value2.c, value2.d, value2.e, value2.f);
  }
  function interpolateTransform(parse, pxComma, pxParen, degParen) {
    function pop(s2) {
      return s2.length ? s2.pop() + " " : "";
    }
    function translate(xa, ya, xb, yb, s2, q) {
      if (xa !== xb || ya !== yb) {
        var i = s2.push("translate(", null, pxComma, null, pxParen);
        q.push({ i: i - 4, x: number(xa, xb) }, { i: i - 2, x: number(ya, yb) });
      } else if (xb || yb) {
        s2.push("translate(" + xb + pxComma + yb + pxParen);
      }
    }
    function rotate(a3, b, s2, q) {
      if (a3 !== b) {
        if (a3 - b > 180) b += 360;
        else if (b - a3 > 180) a3 += 360;
        q.push({ i: s2.push(pop(s2) + "rotate(", null, degParen) - 2, x: number(a3, b) });
      } else if (b) {
        s2.push(pop(s2) + "rotate(" + b + degParen);
      }
    }
    function skewX(a3, b, s2, q) {
      if (a3 !== b) {
        q.push({ i: s2.push(pop(s2) + "skewX(", null, degParen) - 2, x: number(a3, b) });
      } else if (b) {
        s2.push(pop(s2) + "skewX(" + b + degParen);
      }
    }
    function scale(xa, ya, xb, yb, s2, q) {
      if (xa !== xb || ya !== yb) {
        var i = s2.push(pop(s2) + "scale(", null, ",", null, ")");
        q.push({ i: i - 4, x: number(xa, xb) }, { i: i - 2, x: number(ya, yb) });
      } else if (xb !== 1 || yb !== 1) {
        s2.push(pop(s2) + "scale(" + xb + "," + yb + ")");
      }
    }
    return function(a3, b) {
      var s2 = [], q = [];
      a3 = parse(a3), b = parse(b);
      translate(a3.translateX, a3.translateY, b.translateX, b.translateY, s2, q);
      rotate(a3.rotate, b.rotate, s2, q);
      skewX(a3.skewX, b.skewX, s2, q);
      scale(a3.scaleX, a3.scaleY, b.scaleX, b.scaleY, s2, q);
      a3 = b = null;
      return function(t) {
        var i = -1, n = q.length, o;
        while (++i < n) s2[(o = q[i]).i] = o.x(t);
        return s2.join("");
      };
    };
  }
  var interpolateTransformCss = interpolateTransform(parseCss, "px, ", "px)", "deg)");
  var interpolateTransformSvg = interpolateTransform(parseSvg, ", ", ")", ")");
  var epsilon2 = 1e-12;
  function cosh(x3) {
    return ((x3 = Math.exp(x3)) + 1 / x3) / 2;
  }
  function sinh(x3) {
    return ((x3 = Math.exp(x3)) - 1 / x3) / 2;
  }
  function tanh(x3) {
    return ((x3 = Math.exp(2 * x3)) - 1) / (x3 + 1);
  }
  var zoom = (function zoomRho(rho, rho2, rho4) {
    function zoom4(p0, p1) {
      var ux0 = p0[0], uy0 = p0[1], w0 = p0[2], ux1 = p1[0], uy1 = p1[1], w1 = p1[2], dx = ux1 - ux0, dy = uy1 - uy0, d2 = dx * dx + dy * dy, i, S;
      if (d2 < epsilon2) {
        S = Math.log(w1 / w0) / rho;
        i = function(t) {
          return [
            ux0 + t * dx,
            uy0 + t * dy,
            w0 * Math.exp(rho * t * S)
          ];
        };
      } else {
        var d1 = Math.sqrt(d2), b02 = (w1 * w1 - w0 * w0 + rho4 * d2) / (2 * w0 * rho2 * d1), b12 = (w1 * w1 - w0 * w0 - rho4 * d2) / (2 * w1 * rho2 * d1), r0 = Math.log(Math.sqrt(b02 * b02 + 1) - b02), r1 = Math.log(Math.sqrt(b12 * b12 + 1) - b12);
        S = (r1 - r0) / rho;
        i = function(t) {
          var s2 = t * S, coshr0 = cosh(r0), u = w0 / (rho2 * d1) * (coshr0 * tanh(rho * s2 + r0) - sinh(r0));
          return [
            ux0 + u * dx,
            uy0 + u * dy,
            w0 * coshr0 / cosh(rho * s2 + r0)
          ];
        };
      }
      i.duration = Math.abs(S) * 1e3 * rho / Math.SQRT2;
      return i;
    }
    zoom4.rho = function(_) {
      var _1 = Math.max(1e-3, +_), _2 = _1 * _1, _4 = _2 * _2;
      return zoomRho(_1, _2, _4);
    };
    return zoom4;
  })(Math.SQRT2, 2, 4);
  function hsl2(hue) {
    return function(start2, end) {
      var h = hue((start2 = hsl(start2)).h, (end = hsl(end)).h), s2 = nogamma(start2.s, end.s), l = nogamma(start2.l, end.l), opacity = nogamma(start2.opacity, end.opacity);
      return function(t) {
        start2.h = h(t);
        start2.s = s2(t);
        start2.l = l(t);
        start2.opacity = opacity(t);
        return start2 + "";
      };
    };
  }
  var hsl_default = hsl2(hue$1);
  var hslLong = hsl2(nogamma);
  function hcl2(hue) {
    return function(start2, end) {
      var h = hue((start2 = hcl(start2)).h, (end = hcl(end)).h), c2 = nogamma(start2.c, end.c), l = nogamma(start2.l, end.l), opacity = nogamma(start2.opacity, end.opacity);
      return function(t) {
        start2.h = h(t);
        start2.c = c2(t);
        start2.l = l(t);
        start2.opacity = opacity(t);
        return start2 + "";
      };
    };
  }
  var hcl_default = hcl2(hue$1);
  var hclLong = hcl2(nogamma);
  function cubehelix2(hue) {
    return (function cubehelixGamma(y3) {
      y3 = +y3;
      function cubehelix3(start2, end) {
        var h = hue((start2 = cubehelix(start2)).h, (end = cubehelix(end)).h), s2 = nogamma(start2.s, end.s), l = nogamma(start2.l, end.l), opacity = nogamma(start2.opacity, end.opacity);
        return function(t) {
          start2.h = h(t);
          start2.s = s2(t);
          start2.l = l(Math.pow(t, y3));
          start2.opacity = opacity(t);
          return start2 + "";
        };
      }
      cubehelix3.gamma = cubehelixGamma;
      return cubehelix3;
    })(1);
  }
  var cubehelix_default = cubehelix2(hue$1);
  var cubehelixLong = cubehelix2(nogamma);

  // node_modules/.pnpm/d3-transition@3.0.2_d3-selection@3.0.1/node_modules/d3-transition/dist/d3-transition.mjs
  var emptyOn = dispatch("start", "end", "cancel", "interrupt");
  var emptyTween = [];
  var CREATED = 0;
  var SCHEDULED = 1;
  var STARTING = 2;
  var STARTED = 3;
  var RUNNING = 4;
  var ENDING = 5;
  var ENDED = 6;
  function schedule(node, name, id2, index2, group, timing) {
    var schedules = node.__transition;
    if (!schedules) node.__transition = {};
    else if (id2 in schedules) return;
    create(node, id2, {
      name,
      index: index2,
      // For context during callback.
      group,
      // For context during callback.
      on: emptyOn,
      tween: emptyTween,
      time: timing.time,
      delay: timing.delay,
      duration: timing.duration,
      ease: timing.ease,
      timer: null,
      state: CREATED
    });
  }
  function init(node, id2) {
    var schedule2 = get2(node, id2);
    if (schedule2.state > CREATED) throw new Error("too late; already scheduled");
    return schedule2;
  }
  function set2(node, id2) {
    var schedule2 = get2(node, id2);
    if (schedule2.state > STARTED) throw new Error("too late; already running");
    return schedule2;
  }
  function get2(node, id2) {
    var schedule2 = node.__transition;
    if (!schedule2 || !(schedule2 = schedule2[id2])) throw new Error("transition not found");
    return schedule2;
  }
  function create(node, id2, self) {
    var schedules = node.__transition, tween;
    schedules[id2] = self;
    self.timer = timer(schedule2, 0, self.time);
    function schedule2(elapsed) {
      self.state = SCHEDULED;
      self.timer.restart(start2, self.delay, self.time);
      if (self.delay <= elapsed) start2(elapsed - self.delay);
    }
    function start2(elapsed) {
      var i, j, n, o;
      if (self.state !== SCHEDULED) return stop();
      for (i in schedules) {
        o = schedules[i];
        if (o.name !== self.name) continue;
        if (o.state === STARTED) return timeout(start2);
        if (o.state === RUNNING) {
          o.state = ENDED;
          o.timer.stop();
          o.on.call("interrupt", node, node.__data__, o.index, o.group);
          delete schedules[i];
        } else if (+i < id2) {
          o.state = ENDED;
          o.timer.stop();
          o.on.call("cancel", node, node.__data__, o.index, o.group);
          delete schedules[i];
        }
      }
      timeout(function() {
        if (self.state === STARTED) {
          self.state = RUNNING;
          self.timer.restart(tick, self.delay, self.time);
          tick(elapsed);
        }
      });
      self.state = STARTING;
      self.on.call("start", node, node.__data__, self.index, self.group);
      if (self.state !== STARTING) return;
      self.state = STARTED;
      tween = new Array(n = self.tween.length);
      for (i = 0, j = -1; i < n; ++i) {
        if (o = self.tween[i].value.call(node, node.__data__, self.index, self.group)) {
          tween[++j] = o;
        }
      }
      tween.length = j + 1;
    }
    function tick(elapsed) {
      var t = elapsed < self.duration ? self.ease.call(null, elapsed / self.duration) : (self.timer.restart(stop), self.state = ENDING, 1), i = -1, n = tween.length;
      while (++i < n) {
        tween[i].call(node, t);
      }
      if (self.state === ENDING) {
        self.on.call("end", node, node.__data__, self.index, self.group);
        stop();
      }
    }
    function stop() {
      self.state = ENDED;
      self.timer.stop();
      delete schedules[id2];
      for (var i in schedules) return;
      delete node.__transition;
    }
  }
  function interrupt(node, name) {
    var schedules = node.__transition, schedule2, active, empty2 = true, i;
    if (!schedules) return;
    name = name == null ? null : name + "";
    for (i in schedules) {
      if ((schedule2 = schedules[i]).name !== name) {
        empty2 = false;
        continue;
      }
      active = schedule2.state > STARTING && schedule2.state < ENDING;
      schedule2.state = ENDED;
      schedule2.timer.stop();
      schedule2.on.call(active ? "interrupt" : "cancel", node, node.__data__, schedule2.index, schedule2.group);
      delete schedules[i];
    }
    if (empty2) delete node.__transition;
  }
  function selection_interrupt(name) {
    return this.each(function() {
      interrupt(this, name);
    });
  }
  function tweenRemove(id2, name) {
    var tween0, tween1;
    return function() {
      var schedule2 = set2(this, id2), tween = schedule2.tween;
      if (tween !== tween0) {
        tween1 = tween0 = tween;
        for (var i = 0, n = tween1.length; i < n; ++i) {
          if (tween1[i].name === name) {
            tween1 = tween1.slice();
            tween1.splice(i, 1);
            break;
          }
        }
      }
      schedule2.tween = tween1;
    };
  }
  function tweenFunction(id2, name, value2) {
    var tween0, tween1;
    if (typeof value2 !== "function") throw new Error();
    return function() {
      var schedule2 = set2(this, id2), tween = schedule2.tween;
      if (tween !== tween0) {
        tween1 = (tween0 = tween).slice();
        for (var t = { name, value: value2 }, i = 0, n = tween1.length; i < n; ++i) {
          if (tween1[i].name === name) {
            tween1[i] = t;
            break;
          }
        }
        if (i === n) tween1.push(t);
      }
      schedule2.tween = tween1;
    };
  }
  function transition_tween(name, value2) {
    var id2 = this._id;
    name += "";
    if (arguments.length < 2) {
      var tween = get2(this.node(), id2).tween;
      for (var i = 0, n = tween.length, t; i < n; ++i) {
        if ((t = tween[i]).name === name) {
          return t.value;
        }
      }
      return null;
    }
    return this.each((value2 == null ? tweenRemove : tweenFunction)(id2, name, value2));
  }
  function tweenValue(transition2, name, value2) {
    var id2 = transition2._id;
    transition2.each(function() {
      var schedule2 = set2(this, id2);
      (schedule2.value || (schedule2.value = {}))[name] = value2.apply(this, arguments);
    });
    return function(node) {
      return get2(node, id2).value[name];
    };
  }
  function interpolate(a3, b) {
    var c2;
    return (typeof b === "number" ? number : b instanceof color ? rgb2 : (c2 = color(b)) ? (b = c2, rgb2) : string)(a3, b);
  }
  function attrRemove2(name) {
    return function() {
      this.removeAttribute(name);
    };
  }
  function attrRemoveNS2(fullname) {
    return function() {
      this.removeAttributeNS(fullname.space, fullname.local);
    };
  }
  function attrConstant2(name, interpolate2, value1) {
    var string00, string1 = value1 + "", interpolate0;
    return function() {
      var string0 = this.getAttribute(name);
      return string0 === string1 ? null : string0 === string00 ? interpolate0 : interpolate0 = interpolate2(string00 = string0, value1);
    };
  }
  function attrConstantNS2(fullname, interpolate2, value1) {
    var string00, string1 = value1 + "", interpolate0;
    return function() {
      var string0 = this.getAttributeNS(fullname.space, fullname.local);
      return string0 === string1 ? null : string0 === string00 ? interpolate0 : interpolate0 = interpolate2(string00 = string0, value1);
    };
  }
  function attrFunction2(name, interpolate2, value2) {
    var string00, string10, interpolate0;
    return function() {
      var string0, value1 = value2(this), string1;
      if (value1 == null) return void this.removeAttribute(name);
      string0 = this.getAttribute(name);
      string1 = value1 + "";
      return string0 === string1 ? null : string0 === string00 && string1 === string10 ? interpolate0 : (string10 = string1, interpolate0 = interpolate2(string00 = string0, value1));
    };
  }
  function attrFunctionNS2(fullname, interpolate2, value2) {
    var string00, string10, interpolate0;
    return function() {
      var string0, value1 = value2(this), string1;
      if (value1 == null) return void this.removeAttributeNS(fullname.space, fullname.local);
      string0 = this.getAttributeNS(fullname.space, fullname.local);
      string1 = value1 + "";
      return string0 === string1 ? null : string0 === string00 && string1 === string10 ? interpolate0 : (string10 = string1, interpolate0 = interpolate2(string00 = string0, value1));
    };
  }
  function transition_attr(name, value2) {
    var fullname = namespace(name), i = fullname === "transform" ? interpolateTransformSvg : interpolate;
    return this.attrTween(name, typeof value2 === "function" ? (fullname.local ? attrFunctionNS2 : attrFunction2)(fullname, i, tweenValue(this, "attr." + name, value2)) : value2 == null ? (fullname.local ? attrRemoveNS2 : attrRemove2)(fullname) : (fullname.local ? attrConstantNS2 : attrConstant2)(fullname, i, value2));
  }
  function attrInterpolate(name, i) {
    return function(t) {
      this.setAttribute(name, i.call(this, t));
    };
  }
  function attrInterpolateNS(fullname, i) {
    return function(t) {
      this.setAttributeNS(fullname.space, fullname.local, i.call(this, t));
    };
  }
  function attrTweenNS(fullname, value2) {
    var t02, i0;
    function tween() {
      var i = value2.apply(this, arguments);
      if (i !== i0) t02 = (i0 = i) && attrInterpolateNS(fullname, i);
      return t02;
    }
    tween._value = value2;
    return tween;
  }
  function attrTween(name, value2) {
    var t02, i0;
    function tween() {
      var i = value2.apply(this, arguments);
      if (i !== i0) t02 = (i0 = i) && attrInterpolate(name, i);
      return t02;
    }
    tween._value = value2;
    return tween;
  }
  function transition_attrTween(name, value2) {
    var key = "attr." + name;
    if (arguments.length < 2) return (key = this.tween(key)) && key._value;
    if (value2 == null) return this.tween(key, null);
    if (typeof value2 !== "function") throw new Error();
    var fullname = namespace(name);
    return this.tween(key, (fullname.local ? attrTweenNS : attrTween)(fullname, value2));
  }
  function delayFunction(id2, value2) {
    return function() {
      init(this, id2).delay = +value2.apply(this, arguments);
    };
  }
  function delayConstant(id2, value2) {
    return value2 = +value2, function() {
      init(this, id2).delay = value2;
    };
  }
  function transition_delay(value2) {
    var id2 = this._id;
    return arguments.length ? this.each((typeof value2 === "function" ? delayFunction : delayConstant)(id2, value2)) : get2(this.node(), id2).delay;
  }
  function durationFunction(id2, value2) {
    return function() {
      set2(this, id2).duration = +value2.apply(this, arguments);
    };
  }
  function durationConstant(id2, value2) {
    return value2 = +value2, function() {
      set2(this, id2).duration = value2;
    };
  }
  function transition_duration(value2) {
    var id2 = this._id;
    return arguments.length ? this.each((typeof value2 === "function" ? durationFunction : durationConstant)(id2, value2)) : get2(this.node(), id2).duration;
  }
  function easeConstant(id2, value2) {
    if (typeof value2 !== "function") throw new Error();
    return function() {
      set2(this, id2).ease = value2;
    };
  }
  function transition_ease(value2) {
    var id2 = this._id;
    return arguments.length ? this.each(easeConstant(id2, value2)) : get2(this.node(), id2).ease;
  }
  function easeVarying(id2, value2) {
    return function() {
      var v = value2.apply(this, arguments);
      if (typeof v !== "function") throw new Error();
      set2(this, id2).ease = v;
    };
  }
  function transition_easeVarying(value2) {
    if (typeof value2 !== "function") throw new Error();
    return this.each(easeVarying(this._id, value2));
  }
  function transition_filter(match) {
    if (typeof match !== "function") match = matcher(match);
    for (var groups = this._groups, m2 = groups.length, subgroups = new Array(m2), j = 0; j < m2; ++j) {
      for (var group = groups[j], n = group.length, subgroup = subgroups[j] = [], node, i = 0; i < n; ++i) {
        if ((node = group[i]) && match.call(node, node.__data__, i, group)) {
          subgroup.push(node);
        }
      }
    }
    return new Transition(subgroups, this._parents, this._name, this._id);
  }
  function transition_merge(transition2) {
    if (transition2._id !== this._id) throw new Error();
    for (var groups0 = this._groups, groups1 = transition2._groups, m0 = groups0.length, m1 = groups1.length, m2 = Math.min(m0, m1), merges = new Array(m0), j = 0; j < m2; ++j) {
      for (var group0 = groups0[j], group1 = groups1[j], n = group0.length, merge = merges[j] = new Array(n), node, i = 0; i < n; ++i) {
        if (node = group0[i] || group1[i]) {
          merge[i] = node;
        }
      }
    }
    for (; j < m0; ++j) {
      merges[j] = groups0[j];
    }
    return new Transition(merges, this._parents, this._name, this._id);
  }
  function start(name) {
    return (name + "").trim().split(/^|\s+/).every(function(t) {
      var i = t.indexOf(".");
      if (i >= 0) t = t.slice(0, i);
      return !t || t === "start";
    });
  }
  function onFunction(id2, name, listener) {
    var on0, on1, sit = start(name) ? init : set2;
    return function() {
      var schedule2 = sit(this, id2), on = schedule2.on;
      if (on !== on0) (on1 = (on0 = on).copy()).on(name, listener);
      schedule2.on = on1;
    };
  }
  function transition_on(name, listener) {
    var id2 = this._id;
    return arguments.length < 2 ? get2(this.node(), id2).on.on(name) : this.each(onFunction(id2, name, listener));
  }
  function removeFunction(id2) {
    return function() {
      var parent = this.parentNode;
      for (var i in this.__transition) if (+i !== id2) return;
      if (parent) parent.removeChild(this);
    };
  }
  function transition_remove() {
    return this.on("end.remove", removeFunction(this._id));
  }
  function transition_select(select2) {
    var name = this._name, id2 = this._id;
    if (typeof select2 !== "function") select2 = selector(select2);
    for (var groups = this._groups, m2 = groups.length, subgroups = new Array(m2), j = 0; j < m2; ++j) {
      for (var group = groups[j], n = group.length, subgroup = subgroups[j] = new Array(n), node, subnode, i = 0; i < n; ++i) {
        if ((node = group[i]) && (subnode = select2.call(node, node.__data__, i, group))) {
          if ("__data__" in node) subnode.__data__ = node.__data__;
          subgroup[i] = subnode;
          schedule(subgroup[i], name, id2, i, subgroup, get2(node, id2));
        }
      }
    }
    return new Transition(subgroups, this._parents, name, id2);
  }
  function transition_selectAll(select2) {
    var name = this._name, id2 = this._id;
    if (typeof select2 !== "function") select2 = selectorAll(select2);
    for (var groups = this._groups, m2 = groups.length, subgroups = [], parents = [], j = 0; j < m2; ++j) {
      for (var group = groups[j], n = group.length, node, i = 0; i < n; ++i) {
        if (node = group[i]) {
          for (var children2 = select2.call(node, node.__data__, i, group), child, inherit2 = get2(node, id2), k2 = 0, l = children2.length; k2 < l; ++k2) {
            if (child = children2[k2]) {
              schedule(child, name, id2, k2, children2, inherit2);
            }
          }
          subgroups.push(children2);
          parents.push(node);
        }
      }
    }
    return new Transition(subgroups, parents, name, id2);
  }
  var Selection2 = selection.prototype.constructor;
  function transition_selection() {
    return new Selection2(this._groups, this._parents);
  }
  function styleNull(name, interpolate2) {
    var string00, string10, interpolate0;
    return function() {
      var string0 = styleValue(this, name), string1 = (this.style.removeProperty(name), styleValue(this, name));
      return string0 === string1 ? null : string0 === string00 && string1 === string10 ? interpolate0 : interpolate0 = interpolate2(string00 = string0, string10 = string1);
    };
  }
  function styleRemove2(name) {
    return function() {
      this.style.removeProperty(name);
    };
  }
  function styleConstant2(name, interpolate2, value1) {
    var string00, string1 = value1 + "", interpolate0;
    return function() {
      var string0 = styleValue(this, name);
      return string0 === string1 ? null : string0 === string00 ? interpolate0 : interpolate0 = interpolate2(string00 = string0, value1);
    };
  }
  function styleFunction2(name, interpolate2, value2) {
    var string00, string10, interpolate0;
    return function() {
      var string0 = styleValue(this, name), value1 = value2(this), string1 = value1 + "";
      if (value1 == null) string1 = value1 = (this.style.removeProperty(name), styleValue(this, name));
      return string0 === string1 ? null : string0 === string00 && string1 === string10 ? interpolate0 : (string10 = string1, interpolate0 = interpolate2(string00 = string0, value1));
    };
  }
  function styleMaybeRemove(id2, name) {
    var on0, on1, listener0, key = "style." + name, event = "end." + key, remove2;
    return function() {
      var schedule2 = set2(this, id2), on = schedule2.on, listener = schedule2.value[key] == null ? remove2 || (remove2 = styleRemove2(name)) : void 0;
      if (on !== on0 || listener0 !== listener) (on1 = (on0 = on).copy()).on(event, listener0 = listener);
      schedule2.on = on1;
    };
  }
  function transition_style(name, value2, priority) {
    var i = (name += "") === "transform" ? interpolateTransformCss : interpolate;
    return value2 == null ? this.styleTween(name, styleNull(name, i)).on("end.style." + name, styleRemove2(name)) : typeof value2 === "function" ? this.styleTween(name, styleFunction2(name, i, tweenValue(this, "style." + name, value2))).each(styleMaybeRemove(this._id, name)) : this.styleTween(name, styleConstant2(name, i, value2), priority).on("end.style." + name, null);
  }
  function styleInterpolate(name, i, priority) {
    return function(t) {
      this.style.setProperty(name, i.call(this, t), priority);
    };
  }
  function styleTween(name, value2, priority) {
    var t, i0;
    function tween() {
      var i = value2.apply(this, arguments);
      if (i !== i0) t = (i0 = i) && styleInterpolate(name, i, priority);
      return t;
    }
    tween._value = value2;
    return tween;
  }
  function transition_styleTween(name, value2, priority) {
    var key = "style." + (name += "");
    if (arguments.length < 2) return (key = this.tween(key)) && key._value;
    if (value2 == null) return this.tween(key, null);
    if (typeof value2 !== "function") throw new Error();
    return this.tween(key, styleTween(name, value2, priority == null ? "" : priority));
  }
  function textConstant2(value2) {
    return function() {
      this.textContent = value2;
    };
  }
  function textFunction2(value2) {
    return function() {
      var value1 = value2(this);
      this.textContent = value1 == null ? "" : value1;
    };
  }
  function transition_text(value2) {
    return this.tween("text", typeof value2 === "function" ? textFunction2(tweenValue(this, "text", value2)) : textConstant2(value2 == null ? "" : value2 + ""));
  }
  function textInterpolate(i) {
    return function(t) {
      this.textContent = i.call(this, t);
    };
  }
  function textTween(value2) {
    var t02, i0;
    function tween() {
      var i = value2.apply(this, arguments);
      if (i !== i0) t02 = (i0 = i) && textInterpolate(i);
      return t02;
    }
    tween._value = value2;
    return tween;
  }
  function transition_textTween(value2) {
    var key = "text";
    if (arguments.length < 1) return (key = this.tween(key)) && key._value;
    if (value2 == null) return this.tween(key, null);
    if (typeof value2 !== "function") throw new Error();
    return this.tween(key, textTween(value2));
  }
  function transition_transition() {
    var name = this._name, id0 = this._id, id1 = newId();
    for (var groups = this._groups, m2 = groups.length, j = 0; j < m2; ++j) {
      for (var group = groups[j], n = group.length, node, i = 0; i < n; ++i) {
        if (node = group[i]) {
          var inherit2 = get2(node, id0);
          schedule(node, name, id1, i, group, {
            time: inherit2.time + inherit2.delay + inherit2.duration,
            delay: 0,
            duration: inherit2.duration,
            ease: inherit2.ease
          });
        }
      }
    }
    return new Transition(groups, this._parents, name, id1);
  }
  function transition_end() {
    var on0, on1, that = this, id2 = that._id, size = that.size();
    return new Promise(function(resolve, reject) {
      var cancel = { value: reject }, end = { value: function() {
        if (--size === 0) resolve();
      } };
      that.each(function() {
        var schedule2 = set2(this, id2), on = schedule2.on;
        if (on !== on0) {
          on1 = (on0 = on).copy();
          on1._.cancel.push(cancel);
          on1._.interrupt.push(cancel);
          on1._.end.push(end);
        }
        schedule2.on = on1;
      });
      if (size === 0) resolve();
    });
  }
  var id = 0;
  function Transition(groups, parents, name, id2) {
    this._groups = groups;
    this._parents = parents;
    this._name = name;
    this._id = id2;
  }
  function transition(name) {
    return selection().transition(name);
  }
  function newId() {
    return ++id;
  }
  var selection_prototype = selection.prototype;
  Transition.prototype = transition.prototype = {
    constructor: Transition,
    select: transition_select,
    selectAll: transition_selectAll,
    selectChild: selection_prototype.selectChild,
    selectChildren: selection_prototype.selectChildren,
    filter: transition_filter,
    merge: transition_merge,
    selection: transition_selection,
    transition: transition_transition,
    call: selection_prototype.call,
    nodes: selection_prototype.nodes,
    node: selection_prototype.node,
    size: selection_prototype.size,
    empty: selection_prototype.empty,
    each: selection_prototype.each,
    on: transition_on,
    attr: transition_attr,
    attrTween: transition_attrTween,
    style: transition_style,
    styleTween: transition_styleTween,
    text: transition_text,
    textTween: transition_textTween,
    remove: transition_remove,
    tween: transition_tween,
    delay: transition_delay,
    duration: transition_duration,
    ease: transition_ease,
    easeVarying: transition_easeVarying,
    end: transition_end,
    [Symbol.iterator]: selection_prototype[Symbol.iterator]
  };
  var defaultTiming = {
    time: null,
    // Set on use.
    delay: 0,
    duration: 250,
    ease: cubicInOut
  };
  function inherit(node, id2) {
    var timing;
    while (!(timing = node.__transition) || !(timing = timing[id2])) {
      if (!(node = node.parentNode)) {
        throw new Error(`transition ${id2} not found`);
      }
    }
    return timing;
  }
  function selection_transition(name) {
    var id2, timing;
    if (name instanceof Transition) {
      id2 = name._id, name = name._name;
    } else {
      id2 = newId(), (timing = defaultTiming).time = now(), name = name == null ? null : name + "";
    }
    for (var groups = this._groups, m2 = groups.length, j = 0; j < m2; ++j) {
      for (var group = groups[j], n = group.length, node, i = 0; i < n; ++i) {
        if (node = group[i]) {
          schedule(node, name, id2, i, group, timing || inherit(node, id2));
        }
      }
    }
    return new Transition(groups, this._parents, name, id2);
  }
  selection.prototype.interrupt = selection_interrupt;
  selection.prototype.transition = selection_transition;

  // node_modules/.pnpm/d3-zoom@3.0.1/node_modules/d3-zoom/dist/d3-zoom.mjs
  var constant5 = (x3) => () => x3;
  function ZoomEvent(type, {
    sourceEvent: sourceEvent2,
    target,
    transform: transform2,
    dispatch: dispatch2
  }) {
    Object.defineProperties(this, {
      type: { value: type, enumerable: true, configurable: true },
      sourceEvent: { value: sourceEvent2, enumerable: true, configurable: true },
      target: { value: target, enumerable: true, configurable: true },
      transform: { value: transform2, enumerable: true, configurable: true },
      _: { value: dispatch2 }
    });
  }
  function Transform(k2, x3, y3) {
    this.k = k2;
    this.x = x3;
    this.y = y3;
  }
  Transform.prototype = {
    constructor: Transform,
    scale: function(k2) {
      return k2 === 1 ? this : new Transform(this.k * k2, this.x, this.y);
    },
    translate: function(x3, y3) {
      return x3 === 0 & y3 === 0 ? this : new Transform(this.k, this.x + this.k * x3, this.y + this.k * y3);
    },
    apply: function(point2) {
      return [point2[0] * this.k + this.x, point2[1] * this.k + this.y];
    },
    applyX: function(x3) {
      return x3 * this.k + this.x;
    },
    applyY: function(y3) {
      return y3 * this.k + this.y;
    },
    invert: function(location2) {
      return [(location2[0] - this.x) / this.k, (location2[1] - this.y) / this.k];
    },
    invertX: function(x3) {
      return (x3 - this.x) / this.k;
    },
    invertY: function(y3) {
      return (y3 - this.y) / this.k;
    },
    rescaleX: function(x3) {
      return x3.copy().domain(x3.range().map(this.invertX, this).map(x3.invert, x3));
    },
    rescaleY: function(y3) {
      return y3.copy().domain(y3.range().map(this.invertY, this).map(y3.invert, y3));
    },
    toString: function() {
      return "translate(" + this.x + "," + this.y + ") scale(" + this.k + ")";
    }
  };
  var identity2 = new Transform(1, 0, 0);
  transform.prototype = Transform.prototype;
  function transform(node) {
    while (!node.__zoom) if (!(node = node.parentNode)) return identity2;
    return node.__zoom;
  }
  function nopropagation2(event) {
    event.stopImmediatePropagation();
  }
  function noevent2(event) {
    event.preventDefault();
    event.stopImmediatePropagation();
  }
  function defaultFilter2(event) {
    return (!event.ctrlKey || event.type === "wheel") && !event.button;
  }
  function defaultExtent() {
    var e = this;
    if (e instanceof SVGElement) {
      e = e.ownerSVGElement || e;
      if (e.hasAttribute("viewBox")) {
        e = e.viewBox.baseVal;
        return [[e.x, e.y], [e.x + e.width, e.y + e.height]];
      }
      return [[0, 0], [e.width.baseVal.value, e.height.baseVal.value]];
    }
    return [[0, 0], [e.clientWidth, e.clientHeight]];
  }
  function defaultTransform() {
    return this.__zoom || identity2;
  }
  function defaultWheelDelta(event) {
    return -event.deltaY * (event.deltaMode === 1 ? 0.05 : event.deltaMode ? 1 : 2e-3) * (event.ctrlKey ? 10 : 1);
  }
  function defaultTouchable2() {
    return navigator.maxTouchPoints || "ontouchstart" in this;
  }
  function defaultConstrain(transform2, extent, translateExtent) {
    var dx0 = transform2.invertX(extent[0][0]) - translateExtent[0][0], dx1 = transform2.invertX(extent[1][0]) - translateExtent[1][0], dy0 = transform2.invertY(extent[0][1]) - translateExtent[0][1], dy1 = transform2.invertY(extent[1][1]) - translateExtent[1][1];
    return transform2.translate(
      dx1 > dx0 ? (dx0 + dx1) / 2 : Math.min(0, dx0) || Math.max(0, dx1),
      dy1 > dy0 ? (dy0 + dy1) / 2 : Math.min(0, dy0) || Math.max(0, dy1)
    );
  }
  function zoom2() {
    var filter2 = defaultFilter2, extent = defaultExtent, constrain = defaultConstrain, wheelDelta = defaultWheelDelta, touchable = defaultTouchable2, scaleExtent = [0, Infinity], translateExtent = [[-Infinity, -Infinity], [Infinity, Infinity]], duration = 250, interpolate2 = zoom, listeners = dispatch("start", "zoom", "end"), touchstarting, touchfirst, touchending, touchDelay = 500, wheelDelay = 150, clickDistance2 = 0, tapDistance = 10;
    function zoom4(selection2) {
      selection2.property("__zoom", defaultTransform).on("wheel.zoom", wheeled, { passive: false }).on("mousedown.zoom", mousedowned).on("dblclick.zoom", dblclicked).filter(touchable).on("touchstart.zoom", touchstarted).on("touchmove.zoom", touchmoved).on("touchend.zoom touchcancel.zoom", touchended).style("-webkit-tap-highlight-color", "rgba(0,0,0,0)");
    }
    zoom4.transform = function(collection, transform2, point2, event) {
      var selection2 = collection.selection ? collection.selection() : collection;
      selection2.property("__zoom", defaultTransform);
      if (collection !== selection2) {
        schedule2(collection, transform2, point2, event);
      } else {
        selection2.interrupt().each(function() {
          gesture(this, arguments).event(event).start().zoom(null, typeof transform2 === "function" ? transform2.apply(this, arguments) : transform2).end();
        });
      }
    };
    zoom4.scaleBy = function(selection2, k2, p, event) {
      zoom4.scaleTo(selection2, function() {
        var k0 = this.__zoom.k, k1 = typeof k2 === "function" ? k2.apply(this, arguments) : k2;
        return k0 * k1;
      }, p, event);
    };
    zoom4.scaleTo = function(selection2, k2, p, event) {
      zoom4.transform(selection2, function() {
        var e = extent.apply(this, arguments), t02 = this.__zoom, p0 = p == null ? centroid(e) : typeof p === "function" ? p.apply(this, arguments) : p, p1 = t02.invert(p0), k1 = typeof k2 === "function" ? k2.apply(this, arguments) : k2;
        return constrain(translate(scale(t02, k1), p0, p1), e, translateExtent);
      }, p, event);
    };
    zoom4.translateBy = function(selection2, x3, y3, event) {
      zoom4.transform(selection2, function() {
        return constrain(this.__zoom.translate(
          typeof x3 === "function" ? x3.apply(this, arguments) : x3,
          typeof y3 === "function" ? y3.apply(this, arguments) : y3
        ), extent.apply(this, arguments), translateExtent);
      }, null, event);
    };
    zoom4.translateTo = function(selection2, x3, y3, p, event) {
      zoom4.transform(selection2, function() {
        var e = extent.apply(this, arguments), t = this.__zoom, p0 = p == null ? centroid(e) : typeof p === "function" ? p.apply(this, arguments) : p;
        return constrain(identity2.translate(p0[0], p0[1]).scale(t.k).translate(
          typeof x3 === "function" ? -x3.apply(this, arguments) : -x3,
          typeof y3 === "function" ? -y3.apply(this, arguments) : -y3
        ), e, translateExtent);
      }, p, event);
    };
    function scale(transform2, k2) {
      k2 = Math.max(scaleExtent[0], Math.min(scaleExtent[1], k2));
      return k2 === transform2.k ? transform2 : new Transform(k2, transform2.x, transform2.y);
    }
    function translate(transform2, p0, p1) {
      var x3 = p0[0] - p1[0] * transform2.k, y3 = p0[1] - p1[1] * transform2.k;
      return x3 === transform2.x && y3 === transform2.y ? transform2 : new Transform(transform2.k, x3, y3);
    }
    function centroid(extent2) {
      return [(+extent2[0][0] + +extent2[1][0]) / 2, (+extent2[0][1] + +extent2[1][1]) / 2];
    }
    function schedule2(transition2, transform2, point2, event) {
      transition2.on("start.zoom", function() {
        gesture(this, arguments).event(event).start();
      }).on("interrupt.zoom end.zoom", function() {
        gesture(this, arguments).event(event).end();
      }).tween("zoom", function() {
        var that = this, args = arguments, g2 = gesture(that, args).event(event), e = extent.apply(that, args), p = point2 == null ? centroid(e) : typeof point2 === "function" ? point2.apply(that, args) : point2, w = Math.max(e[1][0] - e[0][0], e[1][1] - e[0][1]), a3 = that.__zoom, b = typeof transform2 === "function" ? transform2.apply(that, args) : transform2, i = interpolate2(a3.invert(p).concat(w / a3.k), b.invert(p).concat(w / b.k));
        return function(t) {
          if (t === 1) t = b;
          else {
            var l = i(t), k2 = w / l[2];
            t = new Transform(k2, p[0] - l[0] * k2, p[1] - l[1] * k2);
          }
          g2.zoom(null, t);
        };
      });
    }
    function gesture(that, args, clean) {
      return !clean && that.__zooming || new Gesture(that, args);
    }
    function Gesture(that, args) {
      this.that = that;
      this.args = args;
      this.active = 0;
      this.sourceEvent = null;
      this.extent = extent.apply(that, args);
      this.taps = 0;
    }
    Gesture.prototype = {
      event: function(event) {
        if (event) this.sourceEvent = event;
        return this;
      },
      start: function() {
        if (++this.active === 1) {
          this.that.__zooming = this;
          this.emit("start");
        }
        return this;
      },
      zoom: function(key, transform2) {
        if (this.mouse && key !== "mouse") this.mouse[1] = transform2.invert(this.mouse[0]);
        if (this.touch0 && key !== "touch") this.touch0[1] = transform2.invert(this.touch0[0]);
        if (this.touch1 && key !== "touch") this.touch1[1] = transform2.invert(this.touch1[0]);
        this.that.__zoom = transform2;
        this.emit("zoom");
        return this;
      },
      end: function() {
        if (--this.active === 0) {
          delete this.that.__zooming;
          this.emit("end");
        }
        return this;
      },
      emit: function(type) {
        var d = select(this.that).datum();
        listeners.call(
          type,
          this.that,
          new ZoomEvent(type, {
            sourceEvent: this.sourceEvent,
            target: zoom4,
            transform: this.that.__zoom,
            dispatch: listeners
          }),
          d
        );
      }
    };
    function wheeled(event, ...args) {
      if (!filter2.apply(this, arguments)) return;
      var g2 = gesture(this, args).event(event), t = this.__zoom, k2 = Math.max(scaleExtent[0], Math.min(scaleExtent[1], t.k * Math.pow(2, wheelDelta.apply(this, arguments)))), p = pointer(event);
      if (g2.wheel) {
        if (g2.mouse[0][0] !== p[0] || g2.mouse[0][1] !== p[1]) {
          g2.mouse[1] = t.invert(g2.mouse[0] = p);
        }
        clearTimeout(g2.wheel);
      } else if (t.k === k2) return;
      else {
        g2.mouse = [p, t.invert(p)];
        interrupt(this);
        g2.start();
      }
      noevent2(event);
      g2.wheel = setTimeout(wheelidled, wheelDelay);
      g2.zoom("mouse", constrain(translate(scale(t, k2), g2.mouse[0], g2.mouse[1]), g2.extent, translateExtent));
      function wheelidled() {
        g2.wheel = null;
        g2.end();
      }
    }
    function mousedowned(event, ...args) {
      if (touchending || !filter2.apply(this, arguments)) return;
      var currentTarget = event.currentTarget, g2 = gesture(this, args, true).event(event), v = select(event.view).on("mousemove.zoom", mousemoved, true).on("mouseup.zoom", mouseupped, true), p = pointer(event, currentTarget), x0 = event.clientX, y0 = event.clientY;
      nodrag(event.view);
      nopropagation2(event);
      g2.mouse = [p, this.__zoom.invert(p)];
      interrupt(this);
      g2.start();
      function mousemoved(event2) {
        noevent2(event2);
        if (!g2.moved) {
          var dx = event2.clientX - x0, dy = event2.clientY - y0;
          g2.moved = dx * dx + dy * dy > clickDistance2;
        }
        g2.event(event2).zoom("mouse", constrain(translate(g2.that.__zoom, g2.mouse[0] = pointer(event2, currentTarget), g2.mouse[1]), g2.extent, translateExtent));
      }
      function mouseupped(event2) {
        v.on("mousemove.zoom mouseup.zoom", null);
        yesdrag(event2.view, g2.moved);
        noevent2(event2);
        g2.event(event2).end();
      }
    }
    function dblclicked(event, ...args) {
      if (!filter2.apply(this, arguments)) return;
      var t02 = this.__zoom, p0 = pointer(event.changedTouches ? event.changedTouches[0] : event, this), p1 = t02.invert(p0), k1 = t02.k * (event.shiftKey ? 0.5 : 2), t12 = constrain(translate(scale(t02, k1), p0, p1), extent.apply(this, args), translateExtent);
      noevent2(event);
      if (duration > 0) select(this).transition().duration(duration).call(schedule2, t12, p0, event);
      else select(this).call(zoom4.transform, t12, p0, event);
    }
    function touchstarted(event, ...args) {
      if (!filter2.apply(this, arguments)) return;
      var touches = event.touches, n = touches.length, g2 = gesture(this, args, event.changedTouches.length === n).event(event), started, i, t, p;
      nopropagation2(event);
      for (i = 0; i < n; ++i) {
        t = touches[i], p = pointer(t, this);
        p = [p, this.__zoom.invert(p), t.identifier];
        if (!g2.touch0) g2.touch0 = p, started = true, g2.taps = 1 + !!touchstarting;
        else if (!g2.touch1 && g2.touch0[2] !== p[2]) g2.touch1 = p, g2.taps = 0;
      }
      if (touchstarting) touchstarting = clearTimeout(touchstarting);
      if (started) {
        if (g2.taps < 2) touchfirst = p[0], touchstarting = setTimeout(function() {
          touchstarting = null;
        }, touchDelay);
        interrupt(this);
        g2.start();
      }
    }
    function touchmoved(event, ...args) {
      if (!this.__zooming) return;
      var g2 = gesture(this, args).event(event), touches = event.changedTouches, n = touches.length, i, t, p, l;
      noevent2(event);
      for (i = 0; i < n; ++i) {
        t = touches[i], p = pointer(t, this);
        if (g2.touch0 && g2.touch0[2] === t.identifier) g2.touch0[0] = p;
        else if (g2.touch1 && g2.touch1[2] === t.identifier) g2.touch1[0] = p;
      }
      t = g2.that.__zoom;
      if (g2.touch1) {
        var p0 = g2.touch0[0], l0 = g2.touch0[1], p1 = g2.touch1[0], l1 = g2.touch1[1], dp = (dp = p1[0] - p0[0]) * dp + (dp = p1[1] - p0[1]) * dp, dl = (dl = l1[0] - l0[0]) * dl + (dl = l1[1] - l0[1]) * dl;
        t = scale(t, Math.sqrt(dp / dl));
        p = [(p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2];
        l = [(l0[0] + l1[0]) / 2, (l0[1] + l1[1]) / 2];
      } else if (g2.touch0) p = g2.touch0[0], l = g2.touch0[1];
      else return;
      g2.zoom("touch", constrain(translate(t, p, l), g2.extent, translateExtent));
    }
    function touchended(event, ...args) {
      if (!this.__zooming) return;
      var g2 = gesture(this, args).event(event), touches = event.changedTouches, n = touches.length, i, t;
      nopropagation2(event);
      if (touchending) clearTimeout(touchending);
      touchending = setTimeout(function() {
        touchending = null;
      }, touchDelay);
      for (i = 0; i < n; ++i) {
        t = touches[i];
        if (g2.touch0 && g2.touch0[2] === t.identifier) delete g2.touch0;
        else if (g2.touch1 && g2.touch1[2] === t.identifier) delete g2.touch1;
      }
      if (g2.touch1 && !g2.touch0) g2.touch0 = g2.touch1, delete g2.touch1;
      if (g2.touch0) g2.touch0[1] = this.__zoom.invert(g2.touch0[0]);
      else {
        g2.end();
        if (g2.taps === 2) {
          t = pointer(t, this);
          if (Math.hypot(touchfirst[0] - t[0], touchfirst[1] - t[1]) < tapDistance) {
            var p = select(this).on("dblclick.zoom");
            if (p) p.apply(this, arguments);
          }
        }
      }
    }
    zoom4.wheelDelta = function(_) {
      return arguments.length ? (wheelDelta = typeof _ === "function" ? _ : constant5(+_), zoom4) : wheelDelta;
    };
    zoom4.filter = function(_) {
      return arguments.length ? (filter2 = typeof _ === "function" ? _ : constant5(!!_), zoom4) : filter2;
    };
    zoom4.touchable = function(_) {
      return arguments.length ? (touchable = typeof _ === "function" ? _ : constant5(!!_), zoom4) : touchable;
    };
    zoom4.extent = function(_) {
      return arguments.length ? (extent = typeof _ === "function" ? _ : constant5([[+_[0][0], +_[0][1]], [+_[1][0], +_[1][1]]]), zoom4) : extent;
    };
    zoom4.scaleExtent = function(_) {
      return arguments.length ? (scaleExtent[0] = +_[0], scaleExtent[1] = +_[1], zoom4) : [scaleExtent[0], scaleExtent[1]];
    };
    zoom4.translateExtent = function(_) {
      return arguments.length ? (translateExtent[0][0] = +_[0][0], translateExtent[1][0] = +_[1][0], translateExtent[0][1] = +_[0][1], translateExtent[1][1] = +_[1][1], zoom4) : [[translateExtent[0][0], translateExtent[0][1]], [translateExtent[1][0], translateExtent[1][1]]];
    };
    zoom4.constrain = function(_) {
      return arguments.length ? (constrain = _, zoom4) : constrain;
    };
    zoom4.duration = function(_) {
      return arguments.length ? (duration = +_, zoom4) : duration;
    };
    zoom4.interpolate = function(_) {
      return arguments.length ? (interpolate2 = _, zoom4) : interpolate2;
    };
    zoom4.on = function() {
      var value2 = listeners.on.apply(listeners, arguments);
      return value2 === listeners ? zoom4 : value2;
    };
    zoom4.clickDistance = function(_) {
      return arguments.length ? (clickDistance2 = (_ = +_) * _, zoom4) : Math.sqrt(clickDistance2);
    };
    zoom4.tapDistance = function(_) {
      return arguments.length ? (tapDistance = +_, zoom4) : tapDistance;
    };
    return zoom4;
  }

  // frontend/src/card.ts
  function collapsibleCard(cardId, onExpand) {
    const card = document.getElementById(cardId), head = card.querySelector(".card-head");
    const toggle = () => {
      const collapsed = card.classList.toggle("collapsed");
      head.setAttribute("aria-expanded", String(!collapsed));
      if (!collapsed) onExpand();
    };
    Object.assign(head, { tabIndex: 0 });
    head.setAttribute("role", "button");
    head.setAttribute("aria-expanded", "false");
    head.addEventListener("click", toggle);
    head.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        toggle();
      }
    });
  }

  // frontend/src/colours.ts
  var TYPE_COLOURS = {
    project: "#58a6ff",
    feature: "#3fb950",
    task: "#d29922",
    "user-preferences": "#bc8cff",
    pattern: "#f778ba",
    knowledge: "#56d364"
  };
  var fallbackColour = "#8b949e";
  var MUTED_COLOUR = "#8b949e";
  var statusColours = {
    planned: "#484f58",
    "in-progress": "#d29922",
    blocked: "#f85149",
    resolved: "#3fb950",
    archived: "#484f58"
  };
  var KIND_COLOURS = { read: "#58a6ff", create: "#3fb950", update: "#d29922", delete: "#f85149" };

  // frontend/src/http.ts
  var pending = /* @__PURE__ */ new Map();
  function getJson(url) {
    const existing = pending.get(url);
    if (existing) return existing;
    const promise = fetch(url).then((res) => {
      if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
      return res.json();
    }).finally(() => pending.delete(url));
    pending.set(url, promise);
    return promise;
  }
  async function postJson(url, payload) {
    const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    return { ok: res.ok, status: res.status, body: await res.json().catch(() => ({})) };
  }
  function poll(load, intervalMs) {
    load();
    setInterval(load, intervalMs);
  }

  // frontend/src/lib.ts
  var targetProject = (r) => r.target_project ?? r.project;
  var eventMatchesNode = (d, ev, name) => d.name === name && (!ev.project || !d.project || d.project === ev.project);
  var shouldRefetchGraph = (events, previousPassTs, currentPassTs) => events.some((ev) => ev.kind !== "read") || previousPassTs !== void 0 && previousPassTs !== currentPassTs;
  var filterEntities = (entities, { project = "", types = /* @__PURE__ */ new Set(), statuses = /* @__PURE__ */ new Set() }) => entities.filter((e) => (!project || e.project === project) && (!types.size || types.has(e.entity_type)) && (statuses.size ? statuses.has(e.status) : e.status !== "archived"));
  var MAP_PREFIX = "~map";
  var formatRoute = ({ project, name, map: map2 }) => {
    const path2 = (project ? encodeURIComponent(project) : "") + (name ? "/" + encodeURIComponent(name).replace(/%2F/g, "/") : "");
    return "#" + (map2 ? MAP_PREFIX + (path2 ? "/" + path2 : "") : path2);
  };
  var parseRoute = (hash) => {
    let body = hash.replace(/^#/, "");
    const map2 = body === MAP_PREFIX || body.startsWith(MAP_PREFIX + "/");
    if (map2) body = body.slice(MAP_PREFIX.length + 1);
    const slash = body.indexOf("/");
    try {
      const route = slash < 0 ? { project: decodeURIComponent(body), name: "" } : { project: decodeURIComponent(body.slice(0, slash)), name: decodeURIComponent(body.slice(slash + 1)) };
      return map2 ? { ...route, map: map2 } : route;
    } catch {
      return { project: "", name: "" };
    }
  };
  var neighbourhood = (relations, project, name) => {
    const groups = /* @__PURE__ */ new Map();
    for (const r of relations) {
      const out = r.project === project && r.source === name;
      if (!out && !(targetProject(r) === project && r.target === name)) continue;
      const direction = out ? "out" : "in", key = r.relation_type + "\0" + direction;
      if (!groups.has(key)) groups.set(key, { type: r.relation_type, direction, names: [] });
      groups.get(key).names.push(out ? { project: targetProject(r), name: r.target } : { project: r.project, name: r.source });
    }
    return [...groups.values()].map((g2) => ({ ...g2, names: g2.names.sort((a3, b) => a3.name.localeCompare(b.name) || a3.project.localeCompare(b.project)) })).sort((a3, b) => a3.type.localeCompare(b.type) || a3.direction.localeCompare(b.direction));
  };
  var EGO_MAX_NODES = 60;
  var egoGraph = (relations, project, name, hops = 1, max = EGO_MAX_NODES) => {
    const own = relations.filter((r) => r.project === project), kept = /* @__PURE__ */ new Set([name]);
    let frontier = [name], truncated = false;
    for (let hop = 0; hop < hops && frontier.length && !truncated; hop++) {
      const next = [];
      for (const node of frontier) for (const r of own) {
        const other = r.source === node ? r.target : r.target === node ? r.source : null;
        if (other === null || kept.has(other)) continue;
        if (kept.size >= max) {
          truncated = true;
          break;
        }
        kept.add(other);
        next.push(other);
      }
      frontier = next;
    }
    return { nodes: [...kept], links: own.filter((r) => kept.has(r.source) && kept.has(r.target)), truncated };
  };
  var hitProvenances = (hit) => [...new Set((hit.observations || []).map((o) => o.provenance || "unknown"))];
  var facetCounts = (items, values) => {
    const counts = /* @__PURE__ */ new Map();
    for (const item of items) for (const v of new Set(values(item))) if (v) counts.set(v, (counts.get(v) || 0) + 1);
    return [...counts].sort((a3, b) => b[1] - a3[1] || a3[0].localeCompare(b[0]));
  };
  var filterByProvenance = (hits, provenances) => provenances.size ? hits.filter((h) => hitProvenances(h).some((p) => provenances.has(p))) : hits;
  var OPEN_STATUSES = /* @__PURE__ */ new Set(["in-progress", "blocked"]);
  var openWork = (entities, project = "") => {
    const groups = /* @__PURE__ */ new Map();
    entities.filter((e) => OPEN_STATUSES.has(e.status) && (!project || e.project === project)).sort((a3, b) => (a3.updated_at || "").localeCompare(b.updated_at || "")).forEach((e) => {
      if (!groups.has(e.project)) groups.set(e.project, []);
      groups.get(e.project).push(e);
    });
    return [...groups].map(([name, list]) => ({ project: name, entities: list })).sort((a3, b) => a3.project.localeCompare(b.project));
  };
  var moveSelection = (index2, delta, length) => {
    if (!length) return -1;
    if (index2 < 0) return delta > 0 ? 0 : length - 1;
    return Math.min(length - 1, Math.max(0, index2 + delta));
  };
  var escapeHtml = (text) => String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;");
  function formatDuration(seconds) {
    const s2 = Math.max(0, Math.round(seconds));
    if (s2 < 60) return `${s2}s`;
    const m2 = Math.round(s2 / 60);
    if (m2 < 60) return `${m2}m`;
    const h = Math.floor(m2 / 60);
    return `${h}h ${m2 % 60}m`;
  }
  function settleLayout(sim, budgetMs, now2 = () => performance.now()) {
    const end = now2() + budgetMs;
    while (sim.alpha() >= sim.alphaMin()) {
      if (now2() >= end) return false;
      sim.tick();
    }
    return true;
  }

  // frontend/src/activity.ts
  var tally = { read: 0, create: 0, update: 0, delete: 0 };
  function renderTally() {
    document.getElementById("activity-tally").innerHTML = Object.entries(tally).map(([k2, n]) => `<span><i style="background:${KIND_COLOURS[k2]}"></i>${n}</span>`).join("");
  }
  var feed = document.getElementById("feed");
  function addToFeed(ev) {
    const colour = KIND_COLOURS[ev.kind] || fallbackColour;
    const time = new Date(ev.ts * 1e3).toLocaleTimeString();
    const label = ev.entities.length ? ev.entities.join(", ") : ev.project || "-";
    const row = document.createElement("div");
    row.className = "ev";
    row.style.setProperty("--c", colour);
    row.innerHTML = `<span class="t">${time}</span><span class="k">${ev.kind}</span><span class="n">${label.replace(/</g, "&lt;")} <span class="tool">${ev.tool}</span></span>`;
    feed.prepend(row);
    while (feed.childElementCount > 40) feed.lastElementChild.remove();
  }
  var lastSeq = 0;
  async function fetchActivity() {
    try {
      const data = await getJson(`/api/activity?since=${lastSeq}`);
      if (data.seq === lastSeq) return;
      lastSeq = data.seq;
      if (shouldRefetchGraph(data.events)) hooks.onWrite();
      for (const ev of data.events) {
        tally[ev.kind] = (tally[ev.kind] || 0) + 1;
        for (const name of ev.entities) hooks.onEntity(name, ev);
        addToFeed(ev);
      }
      hooks.onEvents(data.events);
      renderTally();
    } catch {
    }
  }
  async function primeActivity() {
    try {
      const data = await getJson("/api/activity?since=0");
      lastSeq = data.seq;
      for (const ev of data.events.slice(-40)) {
        tally[ev.kind] = (tally[ev.kind] || 0) + 1;
        addToFeed(ev);
      }
      renderTally();
    } catch {
    }
    setInterval(fetchActivity, 800);
  }
  var hooks;
  function initActivity(activityHooks) {
    hooks = activityHooks;
    renderTally();
    primeActivity();
  }

  // frontend/src/dream.ts
  function tierLine(name, cfg, idleSeconds) {
    if (!cfg?.enabled) return "";
    const label = name.charAt(0).toUpperCase() + name.slice(1);
    const remaining = cfg.idle_threshold_seconds - idleSeconds;
    const idleState = remaining <= 0 ? "idle window open" : `~${formatDuration(remaining)} to idle`;
    return `<div class="line">${label}: <span class="em">${idleState}</span></div>`;
  }
  var DREAM_ACTIONS = {
    "merge": { label: "merged", mark: "⇒" },
    "obs-merge": { label: "merged", mark: "⇒" },
    "rename": { label: "renamed", mark: "ren" },
    "relink": { label: "linked", mark: "link" },
    "unlink": { label: "unlinked", mark: "unlink" },
    "archive": { label: "archived", mark: "arc" },
    "delete": { label: "deleted", mark: "del" },
    "obs-delete": { label: "deleted", mark: "del" },
    "trim": { label: "trimmed", mark: "trim" },
    "create": { label: "created", mark: "new" },
    "restore": { label: "restored", mark: "undo" }
  };
  var dreamAction = (op) => DREAM_ACTIONS[op.action] || { label: "demoted", mark: "-1" };
  function renderDream(d) {
    const tiers = d.tiers || {};
    const anyEnabled = d.available && Object.values(tiers).some((c2) => c2?.enabled);
    const head = document.getElementById("dream-head");
    head.classList.toggle("on", !!anyEnabled);
    head.classList.toggle("running", !!d.running);
    document.getElementById("dream-state").textContent = anyEnabled ? "dream · on" : "dream · off";
    document.getElementById("dream-idle").textContent = d.running ? `${d.running} running` : `idle ${formatDuration(d.idle_seconds)}`;
    const body = document.getElementById("dream-body");
    const lines = [];
    const lightEnabled = !!tiers.light?.enabled;
    const heavyEnabled = !!tiers.heavy?.enabled;
    const lightButton = document.getElementById("dream-run-light");
    const heavyButton = document.getElementById("dream-run-heavy");
    lightButton.disabled = !lightEnabled;
    heavyButton.disabled = !heavyEnabled;
    lightButton.title = d.available ? lightEnabled ? "Run a light dream pass now" : "Enable with dream_enabled = true in the mcp-memory config file and restart mcp-memory" : "Dream status unavailable. Set dream_enabled = true in the mcp-memory config file, then restart mcp-memory";
    heavyButton.title = d.available ? heavyEnabled ? "Run a heavy dream pass now" : "Enable with dream_heavy_enabled = true in the mcp-memory config file and restart mcp-memory" : "Dream status unavailable. Set dream_heavy_enabled = true in the mcp-memory config file, then restart mcp-memory";
    const tierLines = ["light", "heavy"].map((n) => tierLine(n, tiers[n], d.idle_seconds)).join("");
    if (tierLines) {
      lines.push(tierLines);
    } else if (!d.available) {
      lines.push(`<div class="line">No dream pass has run yet.</div>`);
    } else {
      lines.push(`<div class="line">Curation is off (opt-in).</div>`);
    }
    const lp = d.last_pass;
    if (lp) {
      const when = new Date(lp.ts * 1e3).toLocaleString();
      const tier = lp.tier === "heavy" ? "heavy" : "light";
      const status = lp.ok ? "" : ' <span style="color:#f85149">(failed)</span>';
      lines.push(`<div class="line">Last ran <span class="pill">${tier}</span>: <span class="em">${when}</span>${status}</div>`);
      const ops = lp.operations || [];
      if (lp.ok && ops.length) {
        const counts = {};
        ops.forEach((op) => {
          const label = dreamAction(op).label;
          counts[label] = (counts[label] || 0) + 1;
        });
        const parts = Object.entries(counts).map(([label, n]) => `${n} ${label}`);
        lines.push(`<div class="line">${parts.join(", ")} last pass:</div>`);
        lines.push('<div id="dream-operations">' + ops.map((op) => {
          const { mark } = dreamAction(op);
          const isMerge = mark === "⇒";
          const isObs = ["obs-merge", "obs-demote", "obs-delete"].includes(op.action);
          const hashAttr = op.hash ? ` data-hash="${op.hash.replace(/"/g, "&quot;")}"` : "";
          return `<div class="dm" data-project="${(op.project || "").replace(/"/g, "&quot;")}" data-name="${(op.name || "").replace(/"/g, "&quot;")}"${hashAttr}><span class="v${isMerge ? " merge" : mark !== "-1" ? " edit" : ""}">${mark}</span>` + (isObs ? `<span class="obs-tag">obs</span>` : "") + `<span class="meta"><span class="nm">${(op.name || "").replace(/</g, "&lt;")}</span>` + (op.reason ? `<span class="why">${op.reason.replace(/</g, "&lt;")}</span>` : "") + `</span></div>`;
        }).join("") + "</div>");
      } else if (lp.ok) {
        lines.push(`<div class="line">Nothing changed last pass.</div>`);
      } else {
        lines.push(`<div class="line" style="color: var(--muted)">${(lp.audit_text || "").replace(/</g, "&lt;")}</div>`);
      }
    }
    body.innerHTML = lines.join("");
  }
  var lastPassTs;
  async function fetchDream() {
    try {
      const d = await getJson("/api/dream");
      const passTs = d.last_pass ? d.last_pass.ts : null;
      if (shouldRefetchGraph([], lastPassTs, passTs)) hooks2.onPassChanged();
      lastPassTs = passTs;
      renderDream(d);
    } catch {
    }
  }
  document.getElementById("dream-body").onclick = (e) => {
    const row = e.target.closest(".dm");
    if (row) hooks2.onSelect(row.dataset.project, row.dataset.name);
  };
  var dreamButtons = [...document.querySelectorAll("#dream-actions button")];
  async function triggerDream(tier) {
    const msg = document.getElementById("dream-action-msg");
    msg.textContent = "";
    for (const b of dreamButtons) b.disabled = true;
    try {
      const { body: data } = await postJson("/api/dream/trigger", { tier });
      if (!data.started) msg.textContent = data.reason || "could not start";
      await fetchDream();
    } catch {
      msg.textContent = "could not start";
    } finally {
      for (const b of dreamButtons) b.disabled = false;
    }
  }
  for (const b of dreamButtons) b.onclick = () => triggerDream(b.dataset.tier);
  var hooks2;
  function initDream(dreamHooks) {
    hooks2 = dreamHooks;
    poll(fetchDream, 5e3);
  }

  // frontend/src/eval.ts
  var EVAL_METRICS = [
    ["query_count", "queries"],
    ["mean_precision_at_k", "precision@k"],
    ["mrr", "MRR"],
    ["mean_recall_at_k", "recall@k"],
    ["mean_ndcg_at_k", "nDCG@k"],
    ["mean_success_at_k", "success@k"]
  ];
  function renderEval(d) {
    document.getElementById("eval-qc").textContent = `@${d.k}`;
    const body = document.getElementById("eval-body");
    body.innerHTML = "";
    for (const [key, label] of EVAL_METRICS) {
      const row = document.createElement("div");
      row.className = "em";
      const lbl = document.createElement("span");
      lbl.className = "lbl";
      lbl.textContent = label;
      const val = document.createElement("span");
      val.className = "val";
      val.textContent = (d[key] || 0).toFixed(2);
      row.append(lbl, val);
      body.append(row);
    }
  }
  async function fetchEval() {
    try {
      renderEval(await getJson("/api/eval"));
    } catch {
    }
  }

  // frontend/src/ego.ts
  var LAYOUT_TICKS = 200;
  var CENTRE_RADIUS = 10;
  var NODE_RADIUS = 6;
  var LABEL_MAX_CHARS = 28;
  function renderEgo({ svg: svg2, caption, entity, relations, entities, hops, onSelect }) {
    const { nodes: names, links: links2, truncated } = egoGraph(relations, entity.project, entity.name, hops);
    const byName = new Map(entities.filter((e) => e.project === entity.project).map((e) => [e.name, e]));
    const width2 = svg2.clientWidth || 420, height2 = svg2.clientHeight || 260;
    const nodes2 = names.map((name, i) => ({ name, entity: byName.get(name), centre: i === 0, ...i === 0 ? { fx: 0, fy: 0 } : {} }));
    const edges = links2.map((l) => ({ source: l.source, target: l.target, type: l.relation_type }));
    simulation(nodes2).force("link", link(edges).id((d) => d.name).distance(90)).force("charge", manyBody().strength(-220)).force("collide", collide(30)).stop().tick(LAYOUT_TICKS);
    const xs = nodes2.map((d) => d.x), ys = nodes2.map((d) => d.y), pad = 40;
    const minX = Math.min(...xs) - pad, minY = Math.min(...ys) - pad;
    const viewW = Math.max(Math.max(...xs) + pad - minX, width2 / 2), viewH = Math.max(Math.max(...ys) + pad - minY, height2 / 2);
    const root2 = select(svg2).attr("viewBox", `${minX} ${minY} ${viewW} ${viewH}`);
    root2.selectAll("*").remove();
    root2.append("g").selectAll("line").data(edges).join("line").attr("class", "link").attr("x1", (d) => d.source.x).attr("y1", (d) => d.source.y).attr("x2", (d) => d.target.x).attr("y2", (d) => d.target.y).append("title").text((d) => `${d.source.name} ${d.type} ${d.target.name}`);
    const node = root2.append("g").selectAll("g").data(nodes2).join("g").attr("class", (d) => "node" + (d.centre ? " centre" : "")).attr("transform", (d) => `translate(${d.x},${d.y})`).attr("tabindex", (d) => d.centre ? null : 0).attr("role", (d) => d.centre ? null : "link").attr("aria-label", (d) => d.name).style("cursor", (d) => d.centre ? "default" : "pointer").on("click", (_e, d) => {
      if (!d.centre) onSelect(d.name);
    }).on("keydown", (e, d) => {
      if (!d.centre && (e.key === "Enter" || e.key === " ")) {
        e.preventDefault();
        onSelect(d.name);
      }
    });
    node.append("circle").attr("r", (d) => d.centre ? CENTRE_RADIUS : NODE_RADIUS).attr("fill", (d) => TYPE_COLOURS[d.entity?.entity_type] || fallbackColour).style("stroke", (d) => d.centre ? null : statusColours[d.entity?.status] || null);
    node.append("text").attr("dy", (d) => (d.centre ? CENTRE_RADIUS : NODE_RADIUS) + 12).attr("text-anchor", "middle").text((d) => d.name.length > LABEL_MAX_CHARS ? d.name.slice(0, LABEL_MAX_CHARS - 1) + "…" : d.name);
    node.append("title").text((d) => [d.name, d.entity?.entity_type, d.entity?.status].filter(Boolean).join(" · "));
    const others = names.length - 1;
    caption.textContent = others ? `${others} neighbour${others === 1 ? "" : "s"} within ${hops} hop${hops === 1 ? "" : "s"}` + (truncated ? " (nearest shown)" : "") : "No relations yet";
  }

  // node_modules/.pnpm/d3-array@3.2.5/node_modules/d3-array/dist/d3-array.mjs
  function ascending2(a3, b) {
    return a3 == null || b == null ? NaN : a3 < b ? -1 : a3 > b ? 1 : a3 >= b ? 0 : NaN;
  }
  function descending(a3, b) {
    return a3 == null || b == null ? NaN : b < a3 ? -1 : b > a3 ? 1 : b >= a3 ? 0 : NaN;
  }
  function bisector(f) {
    let compare1, compare2, delta;
    if (f.length !== 2) {
      compare1 = ascending2;
      compare2 = (d, x3) => ascending2(f(d), x3);
      delta = (d, x3) => f(d) - x3;
    } else {
      compare1 = f === ascending2 || f === descending ? f : zero2;
      compare2 = f;
      delta = f;
    }
    function left(a3, x3, lo = 0, hi = a3.length) {
      if (lo < hi) {
        if (compare1(x3, x3) !== 0) return hi;
        do {
          const mid = lo + hi >>> 1;
          if (compare2(a3[mid], x3) < 0) lo = mid + 1;
          else hi = mid;
        } while (lo < hi);
      }
      return lo;
    }
    function right(a3, x3, lo = 0, hi = a3.length) {
      if (lo < hi) {
        if (compare1(x3, x3) !== 0) return hi;
        do {
          const mid = lo + hi >>> 1;
          if (compare2(a3[mid], x3) <= 0) lo = mid + 1;
          else hi = mid;
        } while (lo < hi);
      }
      return lo;
    }
    function center2(a3, x3, lo = 0, hi = a3.length) {
      const i = left(a3, x3, lo, hi - 1);
      return i > lo && delta(a3[i - 1], x3) > -delta(a3[i], x3) ? i - 1 : i;
    }
    return { left, center: center2, right };
  }
  function zero2() {
    return 0;
  }
  function number2(x3) {
    return x3 === null ? NaN : +x3;
  }
  var ascendingBisect = bisector(ascending2);
  var bisectRight = ascendingBisect.right;
  var bisectLeft = ascendingBisect.left;
  var bisectCenter = bisector(number2).center;
  var blur2 = Blur2(blurf);
  var blurImage = Blur2(blurfImage);
  function Blur2(blur) {
    return function(data, rx, ry = rx) {
      if (!((rx = +rx) >= 0)) throw new RangeError("invalid rx");
      if (!((ry = +ry) >= 0)) throw new RangeError("invalid ry");
      let { data: values, width: width2, height: height2 } = data;
      if (!((width2 = Math.floor(width2)) >= 0)) throw new RangeError("invalid width");
      if (!((height2 = Math.floor(height2 !== void 0 ? height2 : values.length / width2)) >= 0)) throw new RangeError("invalid height");
      if (!width2 || !height2 || !rx && !ry) return data;
      const blurx = rx && blur(rx);
      const blury = ry && blur(ry);
      const temp = values.slice();
      if (blurx && blury) {
        blurh(blurx, temp, values, width2, height2);
        blurh(blurx, values, temp, width2, height2);
        blurh(blurx, temp, values, width2, height2);
        blurv(blury, values, temp, width2, height2);
        blurv(blury, temp, values, width2, height2);
        blurv(blury, values, temp, width2, height2);
      } else if (blurx) {
        blurh(blurx, values, temp, width2, height2);
        blurh(blurx, temp, values, width2, height2);
        blurh(blurx, values, temp, width2, height2);
      } else if (blury) {
        blurv(blury, values, temp, width2, height2);
        blurv(blury, temp, values, width2, height2);
        blurv(blury, values, temp, width2, height2);
      }
      return data;
    };
  }
  function blurh(blur, T, S, w, h) {
    for (let y3 = 0, n = w * h; y3 < n; ) {
      blur(T, S, y3, y3 += w, 1);
    }
  }
  function blurv(blur, T, S, w, h) {
    for (let x3 = 0, n = w * h; x3 < w; ++x3) {
      blur(T, S, x3, x3 + n, w);
    }
  }
  function blurfImage(radius) {
    const blur = blurf(radius);
    return (T, S, start2, stop, step) => {
      start2 <<= 2, stop <<= 2, step <<= 2;
      blur(T, S, start2 + 0, stop + 0, step);
      blur(T, S, start2 + 1, stop + 1, step);
      blur(T, S, start2 + 2, stop + 2, step);
      blur(T, S, start2 + 3, stop + 3, step);
    };
  }
  function blurf(radius) {
    const radius0 = Math.floor(radius);
    if (radius0 === radius) return bluri(radius);
    const t = radius - radius0;
    const w = 2 * radius + 1;
    return (T, S, start2, stop, step) => {
      if (!((stop -= step) >= start2)) return;
      let sum = radius0 * S[start2];
      const s0 = step * radius0;
      const s1 = s0 + step;
      for (let i = start2, j = start2 + s0; i < j; i += step) {
        sum += S[Math.min(stop, i)];
      }
      for (let i = start2, j = stop; i <= j; i += step) {
        sum += S[Math.min(stop, i + s0)];
        T[i] = (sum + t * (S[Math.max(start2, i - s1)] + S[Math.min(stop, i + s1)])) / w;
        sum -= S[Math.max(start2, i - s0)];
      }
    };
  }
  function bluri(radius) {
    const w = 2 * radius + 1;
    return (T, S, start2, stop, step) => {
      if (!((stop -= step) >= start2)) return;
      let sum = radius * S[start2];
      const s2 = step * radius;
      for (let i = start2, j = start2 + s2; i < j; i += step) {
        sum += S[Math.min(stop, i)];
      }
      for (let i = start2, j = stop; i <= j; i += step) {
        sum += S[Math.min(stop, i + s2)];
        T[i] = sum / w;
        sum -= S[Math.max(start2, i - s2)];
      }
    };
  }
  var array2 = Array.prototype;
  var slice = array2.slice;
  var e10 = Math.sqrt(50);
  var e5 = Math.sqrt(10);
  var e2 = Math.sqrt(2);
  function tickSpec(start2, stop, count) {
    const step = (stop - start2) / Math.max(0, count), power = Math.floor(Math.log10(step)), error = step / Math.pow(10, power), factor = error >= e10 ? 10 : error >= e5 ? 5 : error >= e2 ? 2 : 1;
    let i1, i2, inc;
    if (power < 0) {
      inc = Math.pow(10, -power) / factor;
      i1 = Math.round(start2 * inc);
      i2 = Math.round(stop * inc);
      if (i1 / inc < start2) ++i1;
      if (i2 / inc > stop) --i2;
      inc = -inc;
    } else {
      inc = Math.pow(10, power) * factor;
      i1 = Math.round(start2 / inc);
      i2 = Math.round(stop / inc);
      if (i1 * inc < start2) ++i1;
      if (i2 * inc > stop) --i2;
    }
    if (i2 < i1 && 0.5 <= count && count < 2) return tickSpec(start2, stop, count * 2);
    return [i1, i2, inc];
  }
  function ticks(start2, stop, count) {
    stop = +stop, start2 = +start2, count = +count;
    if (!(count > 0)) return [];
    if (start2 === stop) return [start2];
    const reverse = stop < start2, [i1, i2, inc] = reverse ? tickSpec(stop, start2, count) : tickSpec(start2, stop, count);
    if (!(i2 >= i1)) return [];
    const n = i2 - i1 + 1, ticks2 = new Array(n);
    if (reverse) {
      if (inc < 0) for (let i = 0; i < n; ++i) ticks2[i] = (i2 - i) / -inc;
      else for (let i = 0; i < n; ++i) ticks2[i] = (i2 - i) * inc;
    } else {
      if (inc < 0) for (let i = 0; i < n; ++i) ticks2[i] = (i1 + i) / -inc;
      else for (let i = 0; i < n; ++i) ticks2[i] = (i1 + i) * inc;
    }
    return ticks2;
  }
  function tickIncrement(start2, stop, count) {
    stop = +stop, start2 = +start2, count = +count;
    return tickSpec(start2, stop, count)[2];
  }
  function tickStep(start2, stop, count) {
    stop = +stop, start2 = +start2, count = +count;
    const reverse = stop < start2, inc = reverse ? tickIncrement(stop, start2, count) : tickIncrement(start2, stop, count);
    return (reverse ? -1 : 1) * (inc < 0 ? 1 / -inc : inc);
  }
  var shuffle = shuffler(Math.random);
  function shuffler(random) {
    return function shuffle2(array4, i0 = 0, i1 = array4.length) {
      let m2 = i1 - (i0 = +i0);
      while (m2) {
        const i = random() * m2-- | 0, t = array4[m2 + i0];
        array4[m2 + i0] = array4[i + i0];
        array4[i + i0] = t;
      }
      return array4;
    };
  }

  // node_modules/.pnpm/d3-format@3.1.3/node_modules/d3-format/dist/d3-format.mjs
  function formatDecimal(x3) {
    return Math.abs(x3 = Math.round(x3)) >= 1e21 ? x3.toLocaleString("en").replace(/,/g, "") : x3.toString(10);
  }
  function formatDecimalParts(x3, p) {
    if (!isFinite(x3) || x3 === 0) return null;
    var i = (x3 = p ? x3.toExponential(p - 1) : x3.toExponential()).indexOf("e"), coefficient = x3.slice(0, i);
    return [
      coefficient.length > 1 ? coefficient[0] + coefficient.slice(2) : coefficient,
      +x3.slice(i + 1)
    ];
  }
  function exponent2(x3) {
    return x3 = formatDecimalParts(Math.abs(x3)), x3 ? x3[1] : NaN;
  }
  function formatGroup(grouping, thousands) {
    return function(value2, width2) {
      var i = value2.length, t = [], j = 0, g2 = grouping[0], length = 0;
      while (i > 0 && g2 > 0) {
        if (length + g2 + 1 > width2) g2 = Math.max(1, width2 - length);
        t.push(value2.substring(i -= g2, i + g2));
        if ((length += g2 + 1) > width2) break;
        g2 = grouping[j = (j + 1) % grouping.length];
      }
      return t.reverse().join(thousands);
    };
  }
  function formatNumerals(numerals) {
    return function(value2) {
      return value2.replace(/[0-9]/g, function(i) {
        return numerals[+i];
      });
    };
  }
  var re = /^(?:(.)?([<>=^]))?([+\-( ])?([$#])?(0)?(\d+)?(,)?(\.\d+)?(~)?([a-z%])?$/i;
  function formatSpecifier(specifier) {
    if (!(match = re.exec(specifier))) throw new Error("invalid format: " + specifier);
    var match;
    return new FormatSpecifier({
      fill: match[1],
      align: match[2],
      sign: match[3],
      symbol: match[4],
      zero: match[5],
      width: match[6],
      comma: match[7],
      precision: match[8] && match[8].slice(1),
      trim: match[9],
      type: match[10]
    });
  }
  formatSpecifier.prototype = FormatSpecifier.prototype;
  function FormatSpecifier(specifier) {
    this.fill = specifier.fill === void 0 ? " " : specifier.fill + "";
    this.align = specifier.align === void 0 ? ">" : specifier.align + "";
    this.sign = specifier.sign === void 0 ? "-" : specifier.sign + "";
    this.symbol = specifier.symbol === void 0 ? "" : specifier.symbol + "";
    this.zero = !!specifier.zero;
    this.width = specifier.width === void 0 ? void 0 : +specifier.width;
    this.comma = !!specifier.comma;
    this.precision = specifier.precision === void 0 ? void 0 : +specifier.precision;
    this.trim = !!specifier.trim;
    this.type = specifier.type === void 0 ? "" : specifier.type + "";
  }
  FormatSpecifier.prototype.toString = function() {
    return this.fill + this.align + this.sign + this.symbol + (this.zero ? "0" : "") + (this.width === void 0 ? "" : Math.max(1, this.width | 0)) + (this.comma ? "," : "") + (this.precision === void 0 ? "" : "." + Math.max(0, this.precision | 0)) + (this.trim ? "~" : "") + this.type;
  };
  function formatTrim(s2) {
    out: for (var n = s2.length, i = 1, i0 = -1, i1; i < n; ++i) {
      switch (s2[i]) {
        case ".":
          i0 = i1 = i;
          break;
        case "0":
          if (i0 === 0) i0 = i;
          i1 = i;
          break;
        default:
          if (!+s2[i]) break out;
          if (i0 > 0) i0 = 0;
          break;
      }
    }
    return i0 > 0 ? s2.slice(0, i0) + s2.slice(i1 + 1) : s2;
  }
  var prefixExponent;
  function formatPrefixAuto(x3, p) {
    var d = formatDecimalParts(x3, p);
    if (!d) return prefixExponent = void 0, x3.toPrecision(p);
    var coefficient = d[0], exponent3 = d[1], i = exponent3 - (prefixExponent = Math.max(-8, Math.min(8, Math.floor(exponent3 / 3))) * 3) + 1, n = coefficient.length;
    return i === n ? coefficient : i > n ? coefficient + new Array(i - n + 1).join("0") : i > 0 ? coefficient.slice(0, i) + "." + coefficient.slice(i) : "0." + new Array(1 - i).join("0") + formatDecimalParts(x3, Math.max(0, p + i - 1))[0];
  }
  function formatRounded(x3, p) {
    var d = formatDecimalParts(x3, p);
    if (!d) return x3 + "";
    var coefficient = d[0], exponent3 = d[1];
    return exponent3 < 0 ? "0." + new Array(-exponent3).join("0") + coefficient : coefficient.length > exponent3 + 1 ? coefficient.slice(0, exponent3 + 1) + "." + coefficient.slice(exponent3 + 1) : coefficient + new Array(exponent3 - coefficient.length + 2).join("0");
  }
  var formatTypes = {
    "%": (x3, p) => (x3 * 100).toFixed(p),
    "b": (x3) => Math.round(x3).toString(2),
    "c": (x3) => x3 + "",
    "d": formatDecimal,
    "e": (x3, p) => x3.toExponential(p),
    "f": (x3, p) => x3.toFixed(p),
    "g": (x3, p) => x3.toPrecision(p),
    "o": (x3) => Math.round(x3).toString(8),
    "p": (x3, p) => formatRounded(x3 * 100, p),
    "r": formatRounded,
    "s": formatPrefixAuto,
    "X": (x3) => Math.round(x3).toString(16).toUpperCase(),
    "x": (x3) => Math.round(x3).toString(16)
  };
  function identity3(x3) {
    return x3;
  }
  var map = Array.prototype.map;
  var prefixes = ["y", "z", "a", "f", "p", "n", "µ", "m", "", "k", "M", "G", "T", "P", "E", "Z", "Y"];
  function formatLocale(locale2) {
    var group = locale2.grouping === void 0 || locale2.thousands === void 0 ? identity3 : formatGroup(map.call(locale2.grouping, Number), locale2.thousands + ""), currencyPrefix = locale2.currency === void 0 ? "" : locale2.currency[0] + "", currencySuffix = locale2.currency === void 0 ? "" : locale2.currency[1] + "", decimal = locale2.decimal === void 0 ? "." : locale2.decimal + "", numerals = locale2.numerals === void 0 ? identity3 : formatNumerals(map.call(locale2.numerals, String)), percent = locale2.percent === void 0 ? "%" : locale2.percent + "", minus = locale2.minus === void 0 ? "−" : locale2.minus + "", nan = locale2.nan === void 0 ? "NaN" : locale2.nan + "";
    function newFormat(specifier, options) {
      specifier = formatSpecifier(specifier);
      var fill = specifier.fill, align = specifier.align, sign2 = specifier.sign, symbol = specifier.symbol, zero3 = specifier.zero, width2 = specifier.width, comma = specifier.comma, precision = specifier.precision, trim = specifier.trim, type = specifier.type;
      if (type === "n") comma = true, type = "g";
      else if (!formatTypes[type]) precision === void 0 && (precision = 12), trim = true, type = "g";
      if (zero3 || fill === "0" && align === "=") zero3 = true, fill = "0", align = "=";
      var prefix = (options && options.prefix !== void 0 ? options.prefix : "") + (symbol === "$" ? currencyPrefix : symbol === "#" && /[boxX]/.test(type) ? "0" + type.toLowerCase() : ""), suffix = (symbol === "$" ? currencySuffix : /[%p]/.test(type) ? percent : "") + (options && options.suffix !== void 0 ? options.suffix : "");
      var formatType = formatTypes[type], maybeSuffix = /[defgprs%]/.test(type);
      precision = precision === void 0 ? 6 : /[gprs]/.test(type) ? Math.max(1, Math.min(21, precision)) : Math.max(0, Math.min(20, precision));
      function format2(value2) {
        var valuePrefix = prefix, valueSuffix = suffix, i, n, c2;
        if (type === "c") {
          valueSuffix = formatType(value2) + valueSuffix;
          value2 = "";
        } else {
          value2 = +value2;
          var valueNegative = value2 < 0 || 1 / value2 < 0;
          value2 = isNaN(value2) ? nan : formatType(Math.abs(value2), precision);
          if (trim) value2 = formatTrim(value2);
          if (valueNegative && +value2 === 0 && sign2 !== "+") valueNegative = false;
          valuePrefix = (valueNegative ? sign2 === "(" ? sign2 : minus : sign2 === "-" || sign2 === "(" ? "" : sign2) + valuePrefix;
          valueSuffix = (type === "s" && !isNaN(value2) && prefixExponent !== void 0 ? prefixes[8 + prefixExponent / 3] : "") + valueSuffix + (valueNegative && sign2 === "(" ? ")" : "");
          if (maybeSuffix) {
            i = -1, n = value2.length;
            while (++i < n) {
              if (c2 = value2.charCodeAt(i), 48 > c2 || c2 > 57) {
                valueSuffix = (c2 === 46 ? decimal + value2.slice(i + 1) : value2.slice(i)) + valueSuffix;
                value2 = value2.slice(0, i);
                break;
              }
            }
          }
        }
        if (comma && !zero3) value2 = group(value2, Infinity);
        var length = valuePrefix.length + value2.length + valueSuffix.length, padding = length < width2 ? new Array(width2 - length + 1).join(fill) : "";
        if (comma && zero3) value2 = group(padding + value2, padding.length ? width2 - valueSuffix.length : Infinity), padding = "";
        switch (align) {
          case "<":
            value2 = valuePrefix + value2 + valueSuffix + padding;
            break;
          case "=":
            value2 = valuePrefix + padding + value2 + valueSuffix;
            break;
          case "^":
            value2 = padding.slice(0, length = padding.length >> 1) + valuePrefix + value2 + valueSuffix + padding.slice(length);
            break;
          default:
            value2 = padding + valuePrefix + value2 + valueSuffix;
            break;
        }
        return numerals(value2);
      }
      format2.toString = function() {
        return specifier + "";
      };
      return format2;
    }
    function formatPrefix2(specifier, value2) {
      var e = Math.max(-8, Math.min(8, Math.floor(exponent2(value2) / 3))) * 3, k2 = Math.pow(10, -e), f = newFormat((specifier = formatSpecifier(specifier), specifier.type = "f", specifier), { suffix: prefixes[8 + e / 3] });
      return function(value3) {
        return f(k2 * value3);
      };
    }
    return {
      format: newFormat,
      formatPrefix: formatPrefix2
    };
  }
  var locale;
  var format;
  var formatPrefix;
  defaultLocale({
    thousands: ",",
    grouping: [3],
    currency: ["$", ""]
  });
  function defaultLocale(definition) {
    locale = formatLocale(definition);
    format = locale.format;
    formatPrefix = locale.formatPrefix;
    return locale;
  }
  function precisionFixed(step) {
    return Math.max(0, -exponent2(Math.abs(step)));
  }
  function precisionPrefix(step, value2) {
    return Math.max(0, Math.max(-8, Math.min(8, Math.floor(exponent2(value2) / 3))) * 3 - exponent2(Math.abs(step)));
  }
  function precisionRound(step, max) {
    step = Math.abs(step), max = Math.abs(max) - step;
    return Math.max(0, exponent2(max) - exponent2(step)) + 1;
  }

  // node_modules/.pnpm/d3-scale@4.0.3/node_modules/d3-scale/dist/d3-scale.mjs
  function initRange(domain, range2) {
    switch (arguments.length) {
      case 0:
        break;
      case 1:
        this.range(domain);
        break;
      default:
        this.range(range2).domain(domain);
        break;
    }
    return this;
  }
  function constants(x3) {
    return function() {
      return x3;
    };
  }
  function number$1(x3) {
    return +x3;
  }
  var unit = [0, 1];
  function identity$1(x3) {
    return x3;
  }
  function normalize(a3, b) {
    return (b -= a3 = +a3) ? function(x3) {
      return (x3 - a3) / b;
    } : constants(isNaN(b) ? NaN : 0.5);
  }
  function clamper(a3, b) {
    var t;
    if (a3 > b) t = a3, a3 = b, b = t;
    return function(x3) {
      return Math.max(a3, Math.min(b, x3));
    };
  }
  function bimap(domain, range2, interpolate2) {
    var d0 = domain[0], d1 = domain[1], r0 = range2[0], r1 = range2[1];
    if (d1 < d0) d0 = normalize(d1, d0), r0 = interpolate2(r1, r0);
    else d0 = normalize(d0, d1), r0 = interpolate2(r0, r1);
    return function(x3) {
      return r0(d0(x3));
    };
  }
  function polymap(domain, range2, interpolate2) {
    var j = Math.min(domain.length, range2.length) - 1, d = new Array(j), r = new Array(j), i = -1;
    if (domain[j] < domain[0]) {
      domain = domain.slice().reverse();
      range2 = range2.slice().reverse();
    }
    while (++i < j) {
      d[i] = normalize(domain[i], domain[i + 1]);
      r[i] = interpolate2(range2[i], range2[i + 1]);
    }
    return function(x3) {
      var i2 = bisectRight(domain, x3, 1, j) - 1;
      return r[i2](d[i2](x3));
    };
  }
  function copy$1(source, target) {
    return target.domain(source.domain()).range(source.range()).interpolate(source.interpolate()).clamp(source.clamp()).unknown(source.unknown());
  }
  function transformer$2() {
    var domain = unit, range2 = unit, interpolate$1 = value, transform2, untransform, unknown, clamp = identity$1, piecewise2, output, input;
    function rescale() {
      var n = Math.min(domain.length, range2.length);
      if (clamp !== identity$1) clamp = clamper(domain[0], domain[n - 1]);
      piecewise2 = n > 2 ? polymap : bimap;
      output = input = null;
      return scale;
    }
    function scale(x3) {
      return x3 == null || isNaN(x3 = +x3) ? unknown : (output || (output = piecewise2(domain.map(transform2), range2, interpolate$1)))(transform2(clamp(x3)));
    }
    scale.invert = function(y3) {
      return clamp(untransform((input || (input = piecewise2(range2, domain.map(transform2), number)))(y3)));
    };
    scale.domain = function(_) {
      return arguments.length ? (domain = Array.from(_, number$1), rescale()) : domain.slice();
    };
    scale.range = function(_) {
      return arguments.length ? (range2 = Array.from(_), rescale()) : range2.slice();
    };
    scale.rangeRound = function(_) {
      return range2 = Array.from(_), interpolate$1 = round, rescale();
    };
    scale.clamp = function(_) {
      return arguments.length ? (clamp = _ ? true : identity$1, rescale()) : clamp !== identity$1;
    };
    scale.interpolate = function(_) {
      return arguments.length ? (interpolate$1 = _, rescale()) : interpolate$1;
    };
    scale.unknown = function(_) {
      return arguments.length ? (unknown = _, scale) : unknown;
    };
    return function(t, u) {
      transform2 = t, untransform = u;
      return rescale();
    };
  }
  function continuous() {
    return transformer$2()(identity$1, identity$1);
  }
  function tickFormat(start2, stop, count, specifier) {
    var step = tickStep(start2, stop, count), precision;
    specifier = formatSpecifier(specifier == null ? ",f" : specifier);
    switch (specifier.type) {
      case "s": {
        var value2 = Math.max(Math.abs(start2), Math.abs(stop));
        if (specifier.precision == null && !isNaN(precision = precisionPrefix(step, value2))) specifier.precision = precision;
        return formatPrefix(specifier, value2);
      }
      case "":
      case "e":
      case "g":
      case "p":
      case "r": {
        if (specifier.precision == null && !isNaN(precision = precisionRound(step, Math.max(Math.abs(start2), Math.abs(stop))))) specifier.precision = precision - (specifier.type === "e");
        break;
      }
      case "f":
      case "%": {
        if (specifier.precision == null && !isNaN(precision = precisionFixed(step))) specifier.precision = precision - (specifier.type === "%") * 2;
        break;
      }
    }
    return format(specifier);
  }
  function linearish(scale) {
    var domain = scale.domain;
    scale.ticks = function(count) {
      var d = domain();
      return ticks(d[0], d[d.length - 1], count == null ? 10 : count);
    };
    scale.tickFormat = function(count, specifier) {
      var d = domain();
      return tickFormat(d[0], d[d.length - 1], count == null ? 10 : count, specifier);
    };
    scale.nice = function(count) {
      if (count == null) count = 10;
      var d = domain();
      var i0 = 0;
      var i1 = d.length - 1;
      var start2 = d[i0];
      var stop = d[i1];
      var prestep;
      var step;
      var maxIter = 10;
      if (stop < start2) {
        step = start2, start2 = stop, stop = step;
        step = i0, i0 = i1, i1 = step;
      }
      while (maxIter-- > 0) {
        step = tickIncrement(start2, stop, count);
        if (step === prestep) {
          d[i0] = start2;
          d[i1] = stop;
          return domain(d);
        } else if (step > 0) {
          start2 = Math.floor(start2 / step) * step;
          stop = Math.ceil(stop / step) * step;
        } else if (step < 0) {
          start2 = Math.ceil(start2 * step) / step;
          stop = Math.floor(stop * step) / step;
        } else {
          break;
        }
        prestep = step;
      }
      return scale;
    };
    return scale;
  }
  function linear2() {
    var scale = continuous();
    scale.copy = function() {
      return copy$1(scale, linear2());
    };
    initRange.apply(scale, arguments);
    return linearish(scale);
  }

  // node_modules/.pnpm/d3-path@3.1.1/node_modules/d3-path/dist/d3-path.mjs
  var pi2 = Math.PI;
  var tau2 = 2 * pi2;
  var epsilon = 1e-6;
  var tauEpsilon = tau2 - epsilon;
  function append(strings) {
    this._ += strings[0];
    for (let i = 1, n = strings.length; i < n; ++i) {
      this._ += arguments[i] + strings[i];
    }
  }
  function appendRound(digits) {
    let d = Math.floor(digits);
    if (!(d >= 0)) throw new Error(`invalid digits: ${digits}`);
    if (d > 15) return append;
    const k2 = 10 ** d;
    return function(strings) {
      this._ += strings[0];
      for (let i = 1, n = strings.length; i < n; ++i) {
        this._ += Math.round(arguments[i] * k2) / k2 + strings[i];
      }
    };
  }
  function equal(x0, y0, x1, y1) {
    return x0 === x1 && y0 === y1;
  }
  function equalRound(digits) {
    const d = Math.floor(digits);
    if (!(d <= 15)) return equal;
    const k2 = 10 ** d;
    const r = function(value2) {
      return Math.round(value2 * k2);
    };
    return function(x0, y0, x1, y1) {
      return r(x0) === r(x1) && r(y0) === r(y1);
    };
  }
  var Path = class {
    constructor(digits) {
      this._x0 = this._y0 = // start of current subpath
      this._x1 = this._y1 = null;
      this._ = "";
      this._append = digits == null ? append : appendRound(digits);
      this._equal = digits == null ? equal : equalRound(digits);
    }
    moveTo(x3, y3) {
      this._append`M${this._x0 = this._x1 = +x3},${this._y0 = this._y1 = +y3}`;
    }
    closePath() {
      if (this._x1 !== null) {
        this._x1 = this._x0, this._y1 = this._y0;
        this._append`Z`;
      }
    }
    lineTo(x3, y3) {
      this._append`L${this._x1 = +x3},${this._y1 = +y3}`;
    }
    quadraticCurveTo(x1, y1, x3, y3) {
      this._append`Q${+x1},${+y1},${this._x1 = +x3},${this._y1 = +y3}`;
    }
    bezierCurveTo(x1, y1, x22, y22, x3, y3) {
      this._append`C${+x1},${+y1},${+x22},${+y22},${this._x1 = +x3},${this._y1 = +y3}`;
    }
    arcTo(x1, y1, x22, y22, r) {
      x1 = +x1, y1 = +y1, x22 = +x22, y22 = +y22, r = +r;
      if (r < 0) throw new Error(`negative radius: ${r}`);
      let x0 = this._x1, y0 = this._y1, x21 = x22 - x1, y21 = y22 - y1, x01 = x0 - x1, y01 = y0 - y1, l01_2 = x01 * x01 + y01 * y01;
      if (this._x1 === null) {
        this._append`M${this._x1 = x1},${this._y1 = y1}`;
      } else if (!(l01_2 > epsilon)) ;
      else if (!(Math.abs(y01 * x21 - y21 * x01) > epsilon) || !r) {
        this._append`L${this._x1 = x1},${this._y1 = y1}`;
      } else {
        let x20 = x22 - x0, y20 = y22 - y0, l21_2 = x21 * x21 + y21 * y21, l20_2 = x20 * x20 + y20 * y20, l21 = Math.sqrt(l21_2), l01 = Math.sqrt(l01_2), l = r * Math.tan((pi2 - Math.acos((l21_2 + l01_2 - l20_2) / (2 * l21 * l01))) / 2), t01 = l / l01, t21 = l / l21;
        if (Math.abs(t01 - 1) > epsilon) {
          this._append`L${x1 + t01 * x01},${y1 + t01 * y01}`;
        }
        this._append`A${r},${r},0,0,${+(y01 * x20 > x01 * y20)},${this._x1 = x1 + t21 * x21},${this._y1 = y1 + t21 * y21}`;
      }
    }
    arc(x3, y3, r, a0, a1, ccw) {
      x3 = +x3, y3 = +y3, r = +r, ccw = !!ccw;
      if (r < 0) throw new Error(`negative radius: ${r}`);
      let dx = r * Math.cos(a0), dy = r * Math.sin(a0), x0 = x3 + dx, y0 = y3 + dy, cw = 1 ^ ccw, da = ccw ? a0 - a1 : a1 - a0;
      if (this._x1 === null) {
        this._append`M${x0},${y0}`;
      } else if (Math.abs(this._x1 - x0) > epsilon || Math.abs(this._y1 - y0) > epsilon) {
        this._append`L${x0},${y0}`;
      }
      if (!r) return;
      if (da < 0) da = da % tau2 + tau2;
      if (da > tauEpsilon) {
        this._append`A${r},${r},0,1,${cw},${x3 - dx},${y3 - dy}A${r},${r},0,1,${cw},${this._x1 = x0},${this._y1 = y0}`;
      } else if (da > epsilon) {
        const x1 = x3 + r * Math.cos(a1);
        const y1 = y3 + r * Math.sin(a1);
        if (da >= pi2 && this._equal(x0, y0, x1, y1)) {
          da /= 2;
          let a00 = a0 + da;
          this._append`A${r},${r},0,${+(da >= pi2)},${cw},${x3 + r * Math.cos(a00)},${y3 + r * Math.sin(a00)}`;
        }
        this._append`A${r},${r},0,${+(da >= pi2)},${cw},${this._x1 = x1},${this._y1 = y1}`;
      }
    }
    rect(x3, y3, w, h) {
      this._append`M${this._x0 = this._x1 = +x3},${this._y0 = this._y1 = +y3}h${w = +w}v${+h}h${-w}Z`;
    }
    toString() {
      return this._;
    }
  };
  function path() {
    return new Path();
  }
  path.prototype = Path.prototype;

  // node_modules/.pnpm/d3-shape@3.2.1/node_modules/d3-shape/dist/d3-shape.mjs
  function constant6(x3) {
    return function constant7() {
      return x3;
    };
  }
  var cos = Math.cos;
  var sin = Math.sin;
  var sqrt = Math.sqrt;
  var epsilon3 = 1e-12;
  var pi3 = Math.PI;
  var halfPi2 = pi3 / 2;
  var tau3 = 2 * pi3;
  function withPath(shape) {
    let digits = 3;
    shape.digits = function(_) {
      if (!arguments.length) return digits;
      if (_ == null) {
        digits = null;
      } else {
        const d = Math.floor(_);
        if (!(d >= 0)) throw new RangeError(`invalid digits: ${_}`);
        digits = d;
      }
      return shape;
    };
    return () => new Path(digits);
  }
  var slice2 = Array.prototype.slice;
  function array3(x3) {
    return typeof x3 === "object" && "length" in x3 ? x3 : Array.from(x3);
  }
  function Linear(context) {
    this._context = context;
  }
  Linear.prototype = {
    areaStart: function() {
      this._line = 0;
    },
    areaEnd: function() {
      this._line = NaN;
    },
    lineStart: function() {
      this._point = 0;
    },
    lineEnd: function() {
      if (this._line || this._line !== 0 && this._point === 1) this._context.closePath();
      this._line = 1 - this._line;
    },
    point: function(x3, y3) {
      x3 = +x3, y3 = +y3;
      switch (this._point) {
        case 0:
          this._point = 1;
          this._line ? this._context.lineTo(x3, y3) : this._context.moveTo(x3, y3);
          break;
        case 1:
          this._point = 2;
        // falls through
        default:
          this._context.lineTo(x3, y3);
          break;
      }
    }
  };
  function curveLinear(context) {
    return new Linear(context);
  }
  function x2(p) {
    return p[0];
  }
  function y2(p) {
    return p[1];
  }
  function line(x$12, y$12) {
    var defined = constant6(true), context = null, curve = curveLinear, output = null, path2 = withPath(line2);
    x$12 = typeof x$12 === "function" ? x$12 : x$12 === void 0 ? x2 : constant6(x$12);
    y$12 = typeof y$12 === "function" ? y$12 : y$12 === void 0 ? y2 : constant6(y$12);
    function line2(data) {
      var i, n = (data = array3(data)).length, d, defined0 = false, buffer;
      if (context == null) output = curve(buffer = path2());
      for (i = 0; i <= n; ++i) {
        if (!(i < n && defined(d = data[i], i, data)) === defined0) {
          if (defined0 = !defined0) output.lineStart();
          else output.lineEnd();
        }
        if (defined0) output.point(+x$12(d, i, data), +y$12(d, i, data));
      }
      if (buffer) return output = null, buffer + "" || null;
    }
    line2.x = function(_) {
      return arguments.length ? (x$12 = typeof _ === "function" ? _ : constant6(+_), line2) : x$12;
    };
    line2.y = function(_) {
      return arguments.length ? (y$12 = typeof _ === "function" ? _ : constant6(+_), line2) : y$12;
    };
    line2.defined = function(_) {
      return arguments.length ? (defined = typeof _ === "function" ? _ : constant6(!!_), line2) : defined;
    };
    line2.curve = function(_) {
      return arguments.length ? (curve = _, context != null && (output = curve(context)), line2) : curve;
    };
    line2.context = function(_) {
      return arguments.length ? (_ == null ? context = output = null : output = curve(context = _), line2) : context;
    };
    return line2;
  }
  var curveRadialLinear = curveRadial(curveLinear);
  function Radial(curve) {
    this._curve = curve;
  }
  Radial.prototype = {
    areaStart: function() {
      this._curve.areaStart();
    },
    areaEnd: function() {
      this._curve.areaEnd();
    },
    lineStart: function() {
      this._curve.lineStart();
    },
    lineEnd: function() {
      this._curve.lineEnd();
    },
    point: function(a3, r) {
      this._curve.point(r * Math.sin(a3), r * -Math.cos(a3));
    }
  };
  function curveRadial(curve) {
    function radial(context) {
      return new Radial(curve(context));
    }
    radial._curve = curve;
    return radial;
  }
  var sqrt3$2 = sqrt(3);
  var tan30 = sqrt(1 / 3);
  var tan30_2 = tan30 * 2;
  var kr = sin(pi3 / 10) / sin(7 * pi3 / 10);
  var kx = sin(tau3 / 10) * kr;
  var ky = -cos(tau3 / 10) * kr;
  var sqrt3$1 = sqrt(3);
  var sqrt3 = sqrt(3);
  var s = sqrt(3) / 2;
  var k = 1 / sqrt(12);
  var a2 = (k / 2 + 1) * 3;
  function noop2() {
  }
  function point$3(that, x3, y3) {
    that._context.bezierCurveTo(
      (2 * that._x0 + that._x1) / 3,
      (2 * that._y0 + that._y1) / 3,
      (that._x0 + 2 * that._x1) / 3,
      (that._y0 + 2 * that._y1) / 3,
      (that._x0 + 4 * that._x1 + x3) / 6,
      (that._y0 + 4 * that._y1 + y3) / 6
    );
  }
  function Basis(context) {
    this._context = context;
  }
  Basis.prototype = {
    areaStart: function() {
      this._line = 0;
    },
    areaEnd: function() {
      this._line = NaN;
    },
    lineStart: function() {
      this._x0 = this._x1 = this._y0 = this._y1 = NaN;
      this._point = 0;
    },
    lineEnd: function() {
      switch (this._point) {
        case 3:
          point$3(this, this._x1, this._y1);
        // falls through
        case 2:
          this._context.lineTo(this._x1, this._y1);
          break;
      }
      if (this._line || this._line !== 0 && this._point === 1) this._context.closePath();
      this._line = 1 - this._line;
    },
    point: function(x3, y3) {
      x3 = +x3, y3 = +y3;
      switch (this._point) {
        case 0:
          this._point = 1;
          this._line ? this._context.lineTo(x3, y3) : this._context.moveTo(x3, y3);
          break;
        case 1:
          this._point = 2;
          break;
        case 2:
          this._point = 3;
          this._context.lineTo((5 * this._x0 + this._x1) / 6, (5 * this._y0 + this._y1) / 6);
        // falls through
        default:
          point$3(this, x3, y3);
          break;
      }
      this._x0 = this._x1, this._x1 = x3;
      this._y0 = this._y1, this._y1 = y3;
    }
  };
  function BasisClosed(context) {
    this._context = context;
  }
  BasisClosed.prototype = {
    areaStart: noop2,
    areaEnd: noop2,
    lineStart: function() {
      this._x0 = this._x1 = this._x2 = this._x3 = this._x4 = this._y0 = this._y1 = this._y2 = this._y3 = this._y4 = NaN;
      this._point = 0;
    },
    lineEnd: function() {
      switch (this._point) {
        case 1: {
          this._context.moveTo(this._x2, this._y2);
          this._context.closePath();
          break;
        }
        case 2: {
          this._context.moveTo((this._x2 + 2 * this._x3) / 3, (this._y2 + 2 * this._y3) / 3);
          this._context.lineTo((this._x3 + 2 * this._x2) / 3, (this._y3 + 2 * this._y2) / 3);
          this._context.closePath();
          break;
        }
        case 3: {
          this.point(this._x2, this._y2);
          this.point(this._x3, this._y3);
          this.point(this._x4, this._y4);
          break;
        }
      }
    },
    point: function(x3, y3) {
      x3 = +x3, y3 = +y3;
      switch (this._point) {
        case 0:
          this._point = 1;
          this._x2 = x3, this._y2 = y3;
          break;
        case 1:
          this._point = 2;
          this._x3 = x3, this._y3 = y3;
          break;
        case 2:
          this._point = 3;
          this._x4 = x3, this._y4 = y3;
          this._context.moveTo((this._x0 + 4 * this._x1 + x3) / 6, (this._y0 + 4 * this._y1 + y3) / 6);
          break;
        default:
          point$3(this, x3, y3);
          break;
      }
      this._x0 = this._x1, this._x1 = x3;
      this._y0 = this._y1, this._y1 = y3;
    }
  };
  function BasisOpen(context) {
    this._context = context;
  }
  BasisOpen.prototype = {
    areaStart: function() {
      this._line = 0;
    },
    areaEnd: function() {
      this._line = NaN;
    },
    lineStart: function() {
      this._x0 = this._x1 = this._y0 = this._y1 = NaN;
      this._point = 0;
    },
    lineEnd: function() {
      if (this._line || this._line !== 0 && this._point === 3) this._context.closePath();
      this._line = 1 - this._line;
    },
    point: function(x3, y3) {
      x3 = +x3, y3 = +y3;
      switch (this._point) {
        case 0:
          this._point = 1;
          break;
        case 1:
          this._point = 2;
          break;
        case 2:
          this._point = 3;
          var x0 = (this._x0 + 4 * this._x1 + x3) / 6, y0 = (this._y0 + 4 * this._y1 + y3) / 6;
          this._line ? this._context.lineTo(x0, y0) : this._context.moveTo(x0, y0);
          break;
        case 3:
          this._point = 4;
        // falls through
        default:
          point$3(this, x3, y3);
          break;
      }
      this._x0 = this._x1, this._x1 = x3;
      this._y0 = this._y1, this._y1 = y3;
    }
  };
  function Bundle(context, beta) {
    this._basis = new Basis(context);
    this._beta = beta;
  }
  Bundle.prototype = {
    lineStart: function() {
      this._x = [];
      this._y = [];
      this._basis.lineStart();
    },
    lineEnd: function() {
      var x3 = this._x, y3 = this._y, j = x3.length - 1;
      if (j > 0) {
        var x0 = x3[0], y0 = y3[0], dx = x3[j] - x0, dy = y3[j] - y0, i = -1, t;
        while (++i <= j) {
          t = i / j;
          this._basis.point(
            this._beta * x3[i] + (1 - this._beta) * (x0 + t * dx),
            this._beta * y3[i] + (1 - this._beta) * (y0 + t * dy)
          );
        }
      }
      this._x = this._y = null;
      this._basis.lineEnd();
    },
    point: function(x3, y3) {
      this._x.push(+x3);
      this._y.push(+y3);
    }
  };
  var bundle = (function custom10(beta) {
    function bundle2(context) {
      return beta === 1 ? new Basis(context) : new Bundle(context, beta);
    }
    bundle2.beta = function(beta2) {
      return custom10(+beta2);
    };
    return bundle2;
  })(0.85);
  function point$2(that, x3, y3) {
    that._context.bezierCurveTo(
      that._x1 + that._k * (that._x2 - that._x0),
      that._y1 + that._k * (that._y2 - that._y0),
      that._x2 + that._k * (that._x1 - x3),
      that._y2 + that._k * (that._y1 - y3),
      that._x2,
      that._y2
    );
  }
  function Cardinal(context, tension) {
    this._context = context;
    this._k = (1 - tension) / 6;
  }
  Cardinal.prototype = {
    areaStart: function() {
      this._line = 0;
    },
    areaEnd: function() {
      this._line = NaN;
    },
    lineStart: function() {
      this._x0 = this._x1 = this._x2 = this._y0 = this._y1 = this._y2 = NaN;
      this._point = 0;
    },
    lineEnd: function() {
      switch (this._point) {
        case 2:
          this._context.lineTo(this._x2, this._y2);
          break;
        case 3:
          point$2(this, this._x1, this._y1);
          break;
      }
      if (this._line || this._line !== 0 && this._point === 1) this._context.closePath();
      this._line = 1 - this._line;
    },
    point: function(x3, y3) {
      x3 = +x3, y3 = +y3;
      switch (this._point) {
        case 0:
          this._point = 1;
          this._line ? this._context.lineTo(x3, y3) : this._context.moveTo(x3, y3);
          break;
        case 1:
          this._point = 2;
          this._x1 = x3, this._y1 = y3;
          break;
        case 2:
          this._point = 3;
        // falls through
        default:
          point$2(this, x3, y3);
          break;
      }
      this._x0 = this._x1, this._x1 = this._x2, this._x2 = x3;
      this._y0 = this._y1, this._y1 = this._y2, this._y2 = y3;
    }
  };
  var cardinal = (function custom11(tension) {
    function cardinal2(context) {
      return new Cardinal(context, tension);
    }
    cardinal2.tension = function(tension2) {
      return custom11(+tension2);
    };
    return cardinal2;
  })(0);
  function CardinalClosed(context, tension) {
    this._context = context;
    this._k = (1 - tension) / 6;
  }
  CardinalClosed.prototype = {
    areaStart: noop2,
    areaEnd: noop2,
    lineStart: function() {
      this._x0 = this._x1 = this._x2 = this._x3 = this._x4 = this._x5 = this._y0 = this._y1 = this._y2 = this._y3 = this._y4 = this._y5 = NaN;
      this._point = 0;
    },
    lineEnd: function() {
      switch (this._point) {
        case 1: {
          this._context.moveTo(this._x3, this._y3);
          this._context.closePath();
          break;
        }
        case 2: {
          this._context.lineTo(this._x3, this._y3);
          this._context.closePath();
          break;
        }
        case 3: {
          this.point(this._x3, this._y3);
          this.point(this._x4, this._y4);
          this.point(this._x5, this._y5);
          break;
        }
      }
    },
    point: function(x3, y3) {
      x3 = +x3, y3 = +y3;
      switch (this._point) {
        case 0:
          this._point = 1;
          this._x3 = x3, this._y3 = y3;
          break;
        case 1:
          this._point = 2;
          this._context.moveTo(this._x4 = x3, this._y4 = y3);
          break;
        case 2:
          this._point = 3;
          this._x5 = x3, this._y5 = y3;
          break;
        default:
          point$2(this, x3, y3);
          break;
      }
      this._x0 = this._x1, this._x1 = this._x2, this._x2 = x3;
      this._y0 = this._y1, this._y1 = this._y2, this._y2 = y3;
    }
  };
  var cardinalClosed = (function custom12(tension) {
    function cardinal2(context) {
      return new CardinalClosed(context, tension);
    }
    cardinal2.tension = function(tension2) {
      return custom12(+tension2);
    };
    return cardinal2;
  })(0);
  function CardinalOpen(context, tension) {
    this._context = context;
    this._k = (1 - tension) / 6;
  }
  CardinalOpen.prototype = {
    areaStart: function() {
      this._line = 0;
    },
    areaEnd: function() {
      this._line = NaN;
    },
    lineStart: function() {
      this._x0 = this._x1 = this._x2 = this._y0 = this._y1 = this._y2 = NaN;
      this._point = 0;
    },
    lineEnd: function() {
      if (this._line || this._line !== 0 && this._point === 3) this._context.closePath();
      this._line = 1 - this._line;
    },
    point: function(x3, y3) {
      x3 = +x3, y3 = +y3;
      switch (this._point) {
        case 0:
          this._point = 1;
          break;
        case 1:
          this._point = 2;
          break;
        case 2:
          this._point = 3;
          this._line ? this._context.lineTo(this._x2, this._y2) : this._context.moveTo(this._x2, this._y2);
          break;
        case 3:
          this._point = 4;
        // falls through
        default:
          point$2(this, x3, y3);
          break;
      }
      this._x0 = this._x1, this._x1 = this._x2, this._x2 = x3;
      this._y0 = this._y1, this._y1 = this._y2, this._y2 = y3;
    }
  };
  var cardinalOpen = (function custom13(tension) {
    function cardinal2(context) {
      return new CardinalOpen(context, tension);
    }
    cardinal2.tension = function(tension2) {
      return custom13(+tension2);
    };
    return cardinal2;
  })(0);
  function point$1(that, x3, y3) {
    var x1 = that._x1, y1 = that._y1, x22 = that._x2, y22 = that._y2;
    if (that._l01_a > epsilon3) {
      var a3 = 2 * that._l01_2a + 3 * that._l01_a * that._l12_a + that._l12_2a, n = 3 * that._l01_a * (that._l01_a + that._l12_a);
      x1 = (x1 * a3 - that._x0 * that._l12_2a + that._x2 * that._l01_2a) / n;
      y1 = (y1 * a3 - that._y0 * that._l12_2a + that._y2 * that._l01_2a) / n;
    }
    if (that._l23_a > epsilon3) {
      var b = 2 * that._l23_2a + 3 * that._l23_a * that._l12_a + that._l12_2a, m2 = 3 * that._l23_a * (that._l23_a + that._l12_a);
      x22 = (x22 * b + that._x1 * that._l23_2a - x3 * that._l12_2a) / m2;
      y22 = (y22 * b + that._y1 * that._l23_2a - y3 * that._l12_2a) / m2;
    }
    that._context.bezierCurveTo(x1, y1, x22, y22, that._x2, that._y2);
  }
  function CatmullRom(context, alpha) {
    this._context = context;
    this._alpha = alpha;
  }
  CatmullRom.prototype = {
    areaStart: function() {
      this._line = 0;
    },
    areaEnd: function() {
      this._line = NaN;
    },
    lineStart: function() {
      this._x0 = this._x1 = this._x2 = this._y0 = this._y1 = this._y2 = NaN;
      this._l01_a = this._l12_a = this._l23_a = this._l01_2a = this._l12_2a = this._l23_2a = this._point = 0;
    },
    lineEnd: function() {
      switch (this._point) {
        case 2:
          this._context.lineTo(this._x2, this._y2);
          break;
        case 3:
          this.point(this._x2, this._y2);
          break;
      }
      if (this._line || this._line !== 0 && this._point === 1) this._context.closePath();
      this._line = 1 - this._line;
    },
    point: function(x3, y3) {
      x3 = +x3, y3 = +y3;
      if (this._point) {
        var x23 = this._x2 - x3, y23 = this._y2 - y3;
        this._l23_a = Math.sqrt(this._l23_2a = Math.pow(x23 * x23 + y23 * y23, this._alpha));
      }
      switch (this._point) {
        case 0:
          this._point = 1;
          this._line ? this._context.lineTo(x3, y3) : this._context.moveTo(x3, y3);
          break;
        case 1:
          this._point = 2;
          break;
        case 2:
          this._point = 3;
        // falls through
        default:
          point$1(this, x3, y3);
          break;
      }
      this._l01_a = this._l12_a, this._l12_a = this._l23_a;
      this._l01_2a = this._l12_2a, this._l12_2a = this._l23_2a;
      this._x0 = this._x1, this._x1 = this._x2, this._x2 = x3;
      this._y0 = this._y1, this._y1 = this._y2, this._y2 = y3;
    }
  };
  var catmullRom = (function custom14(alpha) {
    function catmullRom2(context) {
      return alpha ? new CatmullRom(context, alpha) : new Cardinal(context, 0);
    }
    catmullRom2.alpha = function(alpha2) {
      return custom14(+alpha2);
    };
    return catmullRom2;
  })(0.5);
  function CatmullRomClosed(context, alpha) {
    this._context = context;
    this._alpha = alpha;
  }
  CatmullRomClosed.prototype = {
    areaStart: noop2,
    areaEnd: noop2,
    lineStart: function() {
      this._x0 = this._x1 = this._x2 = this._x3 = this._x4 = this._x5 = this._y0 = this._y1 = this._y2 = this._y3 = this._y4 = this._y5 = NaN;
      this._l01_a = this._l12_a = this._l23_a = this._l01_2a = this._l12_2a = this._l23_2a = this._point = 0;
    },
    lineEnd: function() {
      switch (this._point) {
        case 1: {
          this._context.moveTo(this._x3, this._y3);
          this._context.closePath();
          break;
        }
        case 2: {
          this._context.lineTo(this._x3, this._y3);
          this._context.closePath();
          break;
        }
        case 3: {
          this.point(this._x3, this._y3);
          this.point(this._x4, this._y4);
          this.point(this._x5, this._y5);
          break;
        }
      }
    },
    point: function(x3, y3) {
      x3 = +x3, y3 = +y3;
      if (this._point) {
        var x23 = this._x2 - x3, y23 = this._y2 - y3;
        this._l23_a = Math.sqrt(this._l23_2a = Math.pow(x23 * x23 + y23 * y23, this._alpha));
      }
      switch (this._point) {
        case 0:
          this._point = 1;
          this._x3 = x3, this._y3 = y3;
          break;
        case 1:
          this._point = 2;
          this._context.moveTo(this._x4 = x3, this._y4 = y3);
          break;
        case 2:
          this._point = 3;
          this._x5 = x3, this._y5 = y3;
          break;
        default:
          point$1(this, x3, y3);
          break;
      }
      this._l01_a = this._l12_a, this._l12_a = this._l23_a;
      this._l01_2a = this._l12_2a, this._l12_2a = this._l23_2a;
      this._x0 = this._x1, this._x1 = this._x2, this._x2 = x3;
      this._y0 = this._y1, this._y1 = this._y2, this._y2 = y3;
    }
  };
  var catmullRomClosed = (function custom15(alpha) {
    function catmullRom2(context) {
      return alpha ? new CatmullRomClosed(context, alpha) : new CardinalClosed(context, 0);
    }
    catmullRom2.alpha = function(alpha2) {
      return custom15(+alpha2);
    };
    return catmullRom2;
  })(0.5);
  function CatmullRomOpen(context, alpha) {
    this._context = context;
    this._alpha = alpha;
  }
  CatmullRomOpen.prototype = {
    areaStart: function() {
      this._line = 0;
    },
    areaEnd: function() {
      this._line = NaN;
    },
    lineStart: function() {
      this._x0 = this._x1 = this._x2 = this._y0 = this._y1 = this._y2 = NaN;
      this._l01_a = this._l12_a = this._l23_a = this._l01_2a = this._l12_2a = this._l23_2a = this._point = 0;
    },
    lineEnd: function() {
      if (this._line || this._line !== 0 && this._point === 3) this._context.closePath();
      this._line = 1 - this._line;
    },
    point: function(x3, y3) {
      x3 = +x3, y3 = +y3;
      if (this._point) {
        var x23 = this._x2 - x3, y23 = this._y2 - y3;
        this._l23_a = Math.sqrt(this._l23_2a = Math.pow(x23 * x23 + y23 * y23, this._alpha));
      }
      switch (this._point) {
        case 0:
          this._point = 1;
          break;
        case 1:
          this._point = 2;
          break;
        case 2:
          this._point = 3;
          this._line ? this._context.lineTo(this._x2, this._y2) : this._context.moveTo(this._x2, this._y2);
          break;
        case 3:
          this._point = 4;
        // falls through
        default:
          point$1(this, x3, y3);
          break;
      }
      this._l01_a = this._l12_a, this._l12_a = this._l23_a;
      this._l01_2a = this._l12_2a, this._l12_2a = this._l23_2a;
      this._x0 = this._x1, this._x1 = this._x2, this._x2 = x3;
      this._y0 = this._y1, this._y1 = this._y2, this._y2 = y3;
    }
  };
  var catmullRomOpen = (function custom16(alpha) {
    function catmullRom2(context) {
      return alpha ? new CatmullRomOpen(context, alpha) : new CardinalOpen(context, 0);
    }
    catmullRom2.alpha = function(alpha2) {
      return custom16(+alpha2);
    };
    return catmullRom2;
  })(0.5);
  function LinearClosed(context) {
    this._context = context;
  }
  LinearClosed.prototype = {
    areaStart: noop2,
    areaEnd: noop2,
    lineStart: function() {
      this._point = 0;
    },
    lineEnd: function() {
      if (this._point) this._context.closePath();
    },
    point: function(x3, y3) {
      x3 = +x3, y3 = +y3;
      if (this._point) this._context.lineTo(x3, y3);
      else this._point = 1, this._context.moveTo(x3, y3);
    }
  };
  function sign(x3) {
    return x3 < 0 ? -1 : 1;
  }
  function slope3(that, x22, y22) {
    var h0 = that._x1 - that._x0, h1 = x22 - that._x1, s0 = (that._y1 - that._y0) / (h0 || h1 < 0 && -0), s1 = (y22 - that._y1) / (h1 || h0 < 0 && -0), p = (s0 * h1 + s1 * h0) / (h0 + h1);
    return (sign(s0) + sign(s1)) * Math.min(Math.abs(s0), Math.abs(s1), 0.5 * Math.abs(p)) || 0;
  }
  function slope2(that, t) {
    var h = that._x1 - that._x0;
    return h ? (3 * (that._y1 - that._y0) / h - t) / 2 : t;
  }
  function point(that, t02, t12) {
    var x0 = that._x0, y0 = that._y0, x1 = that._x1, y1 = that._y1, dx = (x1 - x0) / 3;
    that._context.bezierCurveTo(x0 + dx, y0 + dx * t02, x1 - dx, y1 - dx * t12, x1, y1);
  }
  function MonotoneX(context) {
    this._context = context;
  }
  MonotoneX.prototype = {
    areaStart: function() {
      this._line = 0;
    },
    areaEnd: function() {
      this._line = NaN;
    },
    lineStart: function() {
      this._x0 = this._x1 = this._y0 = this._y1 = this._t0 = NaN;
      this._point = 0;
    },
    lineEnd: function() {
      switch (this._point) {
        case 2:
          this._context.lineTo(this._x1, this._y1);
          break;
        case 3:
          point(this, this._t0, slope2(this, this._t0));
          break;
      }
      if (this._line || this._line !== 0 && this._point === 1) this._context.closePath();
      this._line = 1 - this._line;
    },
    point: function(x3, y3) {
      var t12 = NaN;
      x3 = +x3, y3 = +y3;
      if (x3 === this._x1 && y3 === this._y1) return;
      switch (this._point) {
        case 0:
          this._point = 1;
          this._line ? this._context.lineTo(x3, y3) : this._context.moveTo(x3, y3);
          break;
        case 1:
          this._point = 2;
          break;
        case 2:
          this._point = 3;
          point(this, slope2(this, t12 = slope3(this, x3, y3)), t12);
          break;
        default:
          point(this, this._t0, t12 = slope3(this, x3, y3));
          break;
      }
      this._x0 = this._x1, this._x1 = x3;
      this._y0 = this._y1, this._y1 = y3;
      this._t0 = t12;
    }
  };
  function MonotoneY(context) {
    this._context = new ReflectContext(context);
  }
  (MonotoneY.prototype = Object.create(MonotoneX.prototype)).point = function(x3, y3) {
    MonotoneX.prototype.point.call(this, y3, x3);
  };
  function ReflectContext(context) {
    this._context = context;
  }
  ReflectContext.prototype = {
    moveTo: function(x3, y3) {
      this._context.moveTo(y3, x3);
    },
    closePath: function() {
      this._context.closePath();
    },
    lineTo: function(x3, y3) {
      this._context.lineTo(y3, x3);
    },
    bezierCurveTo: function(x1, y1, x22, y22, x3, y3) {
      this._context.bezierCurveTo(y1, x1, y22, x22, y3, x3);
    }
  };
  function Natural(context) {
    this._context = context;
  }
  Natural.prototype = {
    areaStart: function() {
      this._line = 0;
    },
    areaEnd: function() {
      this._line = NaN;
    },
    lineStart: function() {
      this._x = [];
      this._y = [];
    },
    lineEnd: function() {
      var x3 = this._x, y3 = this._y, n = x3.length;
      if (n) {
        this._line ? this._context.lineTo(x3[0], y3[0]) : this._context.moveTo(x3[0], y3[0]);
        if (n === 2) {
          this._context.lineTo(x3[1], y3[1]);
        } else {
          var px = controlPoints(x3), py = controlPoints(y3);
          for (var i0 = 0, i1 = 1; i1 < n; ++i0, ++i1) {
            this._context.bezierCurveTo(px[0][i0], py[0][i0], px[1][i0], py[1][i0], x3[i1], y3[i1]);
          }
        }
      }
      if (this._line || this._line !== 0 && n === 1) this._context.closePath();
      this._line = 1 - this._line;
      this._x = this._y = null;
    },
    point: function(x3, y3) {
      this._x.push(+x3);
      this._y.push(+y3);
    }
  };
  function controlPoints(x3) {
    var i, n = x3.length - 1, m2, a3 = new Array(n), b = new Array(n), r = new Array(n);
    a3[0] = 0, b[0] = 2, r[0] = x3[0] + 2 * x3[1];
    for (i = 1; i < n - 1; ++i) a3[i] = 1, b[i] = 4, r[i] = 4 * x3[i] + 2 * x3[i + 1];
    a3[n - 1] = 2, b[n - 1] = 7, r[n - 1] = 8 * x3[n - 1] + x3[n];
    for (i = 1; i < n; ++i) m2 = a3[i] / b[i - 1], b[i] -= m2, r[i] -= m2 * r[i - 1];
    a3[n - 1] = r[n - 1] / b[n - 1];
    for (i = n - 2; i >= 0; --i) a3[i] = (r[i] - a3[i + 1]) / b[i];
    b[n - 1] = (x3[n] + a3[n - 1]) / 2;
    for (i = 0; i < n - 1; ++i) b[i] = 2 * x3[i + 1] - a3[i + 1];
    return [a3, b];
  }
  function Step(context, t) {
    this._context = context;
    this._t = t;
  }
  Step.prototype = {
    areaStart: function() {
      this._line = 0;
    },
    areaEnd: function() {
      this._line = NaN;
    },
    lineStart: function() {
      this._x = this._y = NaN;
      this._point = 0;
    },
    lineEnd: function() {
      if (0 < this._t && this._t < 1 && this._point === 2) this._context.lineTo(this._x, this._y);
      if (this._line || this._line !== 0 && this._point === 1) this._context.closePath();
      if (this._line >= 0) this._t = 1 - this._t, this._line = 1 - this._line;
    },
    point: function(x3, y3) {
      x3 = +x3, y3 = +y3;
      switch (this._point) {
        case 0:
          this._point = 1;
          this._line ? this._context.lineTo(x3, y3) : this._context.moveTo(x3, y3);
          break;
        case 1:
          this._point = 2;
        // falls through
        default: {
          if (this._t <= 0) {
            this._context.lineTo(this._x, y3);
            this._context.lineTo(x3, y3);
          } else {
            var x1 = this._x * (1 - this._t) + x3 * this._t;
            this._context.lineTo(x1, this._y);
            this._context.lineTo(x1, y3);
          }
          break;
        }
      }
      this._x = x3, this._y = y3;
    }
  };

  // frontend/src/usage-trend.ts
  var SPARK_W = 120;
  var SPARK_H = 24;
  function renderUsageTrend(d) {
    const series = d.series || [];
    const byTool = /* @__PURE__ */ new Map();
    let totalCalls = 0;
    for (const row of series) {
      if (!byTool.has(row.tool)) byTool.set(row.tool, []);
      byTool.get(row.tool).push(row);
      totalCalls += row.call_count;
    }
    document.getElementById("usage-trend-total").textContent = totalCalls ? `${totalCalls} call${totalCalls === 1 ? "" : "s"}` : "";
    const body = document.getElementById("usage-trend-body");
    body.innerHTML = "";
    const tools = [...byTool.keys()].sort();
    for (const tool of tools) {
      const buckets = byTool.get(tool);
      const calls = buckets.reduce((sum, b) => sum + b.call_count, 0);
      const row = document.createElement("div");
      row.className = "ut";
      const name = document.createElement("span");
      name.className = "nm";
      name.textContent = tool;
      const spark = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      spark.setAttribute("class", "spark");
      spark.setAttribute("width", String(SPARK_W));
      spark.setAttribute("height", String(SPARK_H));
      const values = buckets.map((b) => b.call_count);
      const x3 = linear2().domain([0, Math.max(values.length - 1, 1)]).range([1, SPARK_W - 1]);
      const y3 = linear2().domain([0, Math.max(...values, 1)]).range([SPARK_H - 2, 2]);
      const line2 = line().x((_, i) => x3(i)).y((v) => y3(v));
      const path2 = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path2.setAttribute("d", line2(values) || "");
      spark.append(path2);
      const cnt = document.createElement("span");
      cnt.className = "cnt";
      cnt.textContent = calls;
      row.append(name, spark, cnt);
      body.append(row);
    }
  }
  async function fetchUsageTrend() {
    try {
      renderUsageTrend(await getJson("/api/usage-trend"));
    } catch {
    }
  }

  // frontend/src/main.ts
  var CONFIG = JSON.parse(document.getElementById("vis-config").textContent);
  var MAX_VOTE_MAGNITUDE = CONFIG.maxVoteMagnitude;
  var svg = select("#map");
  var width = () => svg.node().clientWidth || window.innerWidth;
  var height = () => svg.node().clientHeight || window.innerHeight;
  var g = svg.append("g");
  var linkLayer = g.append("g");
  var labelLayer = g.append("g");
  var nodeLayer = g.append("g");
  var focusIds = null;
  var lastUserInteract = 0;
  var refitView = true;
  var FOLLOW_SCALE = 1.5;
  var FOLLOW_COOLDOWN = 2500;
  var FIT_MS = 600;
  var LAYOUT_FRAME_MS = 12;
  var LAYOUT_HIDDEN_MS = 1500;
  var ZOOM_MIN = 0.2;
  var ZOOM_MAX = 4;
  var ZOOM_FIT_MARGIN = 0.9;
  var ZOOM_FLOOR = 0.01;
  var LARGE_GRAPH_NODES = 500;
  var LINK_LABEL_MIN_ZOOM = FOLLOW_SCALE;
  var NODE_LABELS_MIN = 12;
  var NODE_LABELS_MAX = 300;
  var NODE_LABELS_HARD_MAX = 1e3;
  var PROJECT_LABELS_MAX = 60;
  var LABEL_ALL_ZOOM = 2.5;
  var LABEL_CELL_WIDTHS = 16;
  var LABEL_CELL_HEIGHTS = 1.4;
  var LABEL_CHAR_EM = 0.56;
  var SEARCH_DIM = 0.25;
  var LINK_COLOUR = "#6e7681";
  var LINK_HIGHLIGHT = "#58a6ff";
  var LINK_OPACITY = 0.55;
  var LINK_SCREEN_PX = 1.25;
  var touchesSelection = (l) => l.source.id === selectedNode || l.target.id === selectedNode;
  var DRAG_TICK_SHARE = 0.6;
  var HIT_SLACK_PX = 4;
  var NODE_RADIUS_MAX = 30;
  var canvas = document.getElementById("graph-canvas");
  var ctx = canvas.getContext("2d");
  var canvasMode = false;
  var zoomMin = ZOOM_MIN;
  var viewTransform = identity2;
  var linkPx = () => LINK_SCREEN_PX / viewTransform.k;
  var updateLinkPx = () => svg.style("--link-px", `${linkPx()}px`);
  var largeGraph = () => nodes.length > LARGE_GRAPH_NODES;
  var linkLabelsHidden = () => largeGraph() && viewTransform.k < LINK_LABEL_MIN_ZOOM;
  var labelOrder = [];
  var labelledIds = /* @__PURE__ */ new Set();
  var heldLabels = /* @__PURE__ */ new Set();
  var nodeClass = (d) => "node" + (orphans.has(d.id) ? " orphan" : "") + (d.id === selectedNode ? " selected" : "") + (d.entity_type === "project" ? " project-node" : "") + (labelledIds.has(d.id) ? " labelled" : "");
  var nodeAt = (x3, y3) => {
    if (!simulation2) return null;
    const slack = HIT_SLACK_PX / viewTransform.k, d = simulation2.find(x3, y3, NODE_RADIUS_MAX + slack);
    return d && Math.hypot(d.x - x3, d.y - y3) <= nodeRadius(d) + slack ? d : null;
  };
  var nodeUnder = (e) => nodeAt(...pointer(e.changedTouches ? e.changedTouches[0] : e, g.node()));
  var onNodeGestureStart = (e) => (e.type === "mousedown" || e.type === "touchstart") && nodeUnder(e);
  var zoom3 = zoom2().scaleExtent([zoomMin, ZOOM_MAX]).filter((e) => !e.button && (!e.ctrlKey || e.type === "wheel") && !onNodeGestureStart(e)).on("zoom", (e) => {
    viewTransform = e.transform;
    g.attr("transform", e.transform);
    updateLinkPx();
    if (canvasMode) drawCanvas();
    else updateSvgLabels();
    if (e.sourceEvent) {
      lastUserInteract = Date.now();
      refitView = false;
    }
  });
  svg.call(zoom3);
  updateLinkPx();
  function updateZoomExtent() {
    const placed = nodes.filter((d) => Number.isFinite(d.x) && Number.isFinite(d.y));
    if (!placed.length) return;
    if (simulation2 && simulation2.alpha() > simulation2.alphaMin()) zoomMin = ZOOM_FLOOR;
    else {
      const xs = placed.map((d) => d.x), ys = placed.map((d) => d.y), pad = 2 * (Math.max(...placed.map(nodeRadius)) + 40);
      const fit = Math.min(width() / (Math.max(...xs) - Math.min(...xs) + pad), height() / (Math.max(...ys) - Math.min(...ys) + pad));
      zoomMin = Math.max(ZOOM_FLOOR, Math.min(ZOOM_MIN, fit * ZOOM_FIT_MARGIN));
    }
    zoom3.scaleExtent([zoomMin, ZOOM_MAX]);
    if (transform(svg.node()).k < zoomMin) svg.call(zoom3.scaleTo, zoomMin);
  }
  var LINK_DISTANCE = 80;
  var LINK_STRENGTH = 1;
  var GRAVITY = 5e-3;
  var COMPONENT_GAP = 40;
  var simulation2 = null;
  var linkSel;
  var nodeSel;
  var labelSel;
  var currentData = null;
  var selectedNode = null;
  var panelDatum = null;
  var orphans = /* @__PURE__ */ new Set();
  var mergeSource = null;
  var nodes = [];
  var links = [];
  var relCount = /* @__PURE__ */ new Map();
  var nodeKey = (project, name) => project + "\0" + name;
  var connectedIds = (relations) => new Set(relations.flatMap((r) => [nodeKey(r.project, r.source), nodeKey(targetProject(r), r.target)]));
  var mapView = false;
  var routeTo = (project, name = "") => formatRoute({ project, name, map: mapView });
  document.getElementById("panel-close").onclick = () => {
    location.hash = routeTo(shownProject);
  };
  async function castVote(vote) {
    if (!panelDatum) return;
    const { project, name } = panelDatum;
    const up = document.getElementById("vote-up"), down = document.getElementById("vote-down");
    up.disabled = down.disabled = true;
    try {
      const { ok, body: data } = await postJson("/api/vote", { project, name, vote });
      if (!ok) return;
      panelDatum.vote_score = data.vote_score;
      const live = nodes.find((n) => n.id === nodeKey(project, name));
      if (live) live.vote_score = data.vote_score;
      renderVotes(data.vote_score);
    } catch {
    } finally {
      up.disabled = down.disabled = false;
    }
  }
  var voteSizeSelect = document.getElementById("vote-size");
  var voteSize = () => Number(voteSizeSelect.value);
  for (let size = 1; size <= MAX_VOTE_MAGNITUDE; size++) voteSizeSelect.add(new Option(String(size)));
  function labelVoteButtons() {
    document.getElementById("vote-up").textContent = `+${voteSize()}`;
    document.getElementById("vote-down").textContent = `-${voteSize()}`;
  }
  voteSizeSelect.onchange = () => {
    labelVoteButtons();
    if (panelDatum) renderObservations(panelDatum);
  };
  document.getElementById("vote-up").onclick = () => castVote(voteSize());
  document.getElementById("vote-down").onclick = () => castVote(-voteSize());
  var touchObservations = (d) => d.obsVersion = (d.obsVersion || 0) + 1;
  async function castObservationVote(hash, vote, btns) {
    if (!panelDatum) return;
    const d = panelDatum, { project, name } = d;
    for (const b of btns) b.disabled = true;
    try {
      const { ok, body: data } = await postJson("/api/vote-observation", { project, name, observationHash: hash, vote });
      if (!ok) return;
      touchObservations(d);
      (d.observations || []).forEach((o) => {
        if (o.content_hash === hash) o.vote_score = data.vote_score;
      });
      if (panelDatum === d) renderObservations(d);
    } catch {
    } finally {
      for (const b of btns) b.disabled = false;
    }
  }
  async function castObservationMerge(targetHash, btns) {
    if (!panelDatum || !mergeSource) return;
    const d = panelDatum, { project, name } = d;
    const sourceHash = mergeSource;
    for (const b of btns) b.disabled = true;
    try {
      const { ok } = await postJson("/api/merge-observation", { project, name, sourceHash, targetHash });
      if (!ok) return;
      touchObservations(d);
      d.observations = (d.observations || []).filter((o) => o.content_hash !== sourceHash);
      if (panelDatum === d) {
        mergeSource = null;
        renderObservations(d);
      }
    } catch {
    } finally {
      for (const b of btns) b.disabled = false;
    }
  }
  var pathsByProject = {};
  async function loadProjectPaths() {
    try {
      pathsByProject = await getJson("/api/project-paths");
    } catch {
      pathsByProject = {};
    }
    updateControlsPath();
  }
  var knownProjects = /* @__PURE__ */ new Set();
  var selectedProject = () => knownProjects.has(document.getElementById("project").value) ? document.getElementById("project").value : "";
  function updateControlsPath() {
    const paths = shownProject ? pathsByProject[shownProject] || [] : [];
    document.getElementById("controls-path").textContent = paths.join("  -  ");
  }
  async function loadProjects() {
    const projects = await getJson("/api/projects");
    knownProjects = new Set(projects);
    const list = document.getElementById("project-list");
    list.replaceChildren(...projects.map((p) => Object.assign(document.createElement("option"), { value: p })));
    loadProjectPaths();
    applyRoute();
    fetchGraph();
  }
  function buildLegend() {
    const types = document.getElementById("legend-types");
    for (const [name, colour] of Object.entries(TYPE_COLOURS)) {
      types.innerHTML += `<div class="row"><span class="dot" style="background:${colour}"></span>${name}</div>`;
    }
    types.innerHTML += `<div class="row"><span class="dot" style="background:${fallbackColour}"></span>other</div>`;
    const statuses = document.getElementById("legend-statuses");
    for (const [name, colour] of Object.entries(statusColours)) {
      statuses.innerHTML += `<div class="row"><span class="dot" style="border:2px solid ${colour};background:transparent"></span>${name}</div>`;
    }
    statuses.innerHTML += `<div class="row"><span class="dot" style="border:2px dashed #f85149;background:transparent"></span>orphan (no relations)</div>`;
    statuses.innerHTML += `<div class="row"><span class="dot" style="border:2px dashed #d29922;background:transparent"></span>demoted (downvoted)</div>`;
    const acts = document.getElementById("legend-activity");
    for (const [name, colour] of Object.entries(KIND_COLOURS)) {
      acts.innerHTML += `<div class="row"><span class="dot" style="background:${colour};box-shadow:0 0 5px ${colour}"></span>${name}</div>`;
    }
  }
  buildLegend();
  var graphLoad = null;
  var graphStale = false;
  async function fetchGraph() {
    if (graphLoad) {
      graphStale = true;
      return graphLoad;
    }
    graphLoad = loadGraph().finally(() => {
      graphLoad = null;
      if (graphStale) {
        graphStale = false;
        fetchGraph();
      }
    });
    return graphLoad;
  }
  async function loadGraph() {
    try {
      const firstLoad = !currentData;
      currentData = await getJson("/api/graph");
      showGraph();
      if (firstLoad) applyRoute();
      else {
        renderList();
        renderHome();
      }
    } catch (e) {
      document.getElementById("status").textContent = "error: " + e.message;
    }
  }
  function showGraph() {
    const project = shownProject;
    const data = project ? { entities: currentData.entities.filter((e) => e.project === project), relations: currentData.relations.filter((r) => r.project === project && targetProject(r) === project) } : currentData;
    document.getElementById("status").textContent = `${data.entities.length} nodes, ${data.relations.length} edges`;
    const connected = connectedIds(data.relations);
    const orphanCount = data.entities.filter((e) => !connected.has(nodeKey(e.project, e.name)) && e.entity_type !== "project").length;
    if (orphanCount) document.getElementById("status").textContent += `, ${orphanCount} orphan${orphanCount > 1 ? "s" : ""}`;
    const demotedCount = data.entities.filter((e) => (e.vote_score || 0) < 0).length;
    if (demotedCount) document.getElementById("status").textContent += `, ${demotedCount} demoted`;
    if (mapView) render(data);
  }
  var nodeRadius = (d) => 5 + Math.min((relCount.get(d.id) || 0) * 2, NODE_RADIUS_MAX - 5);
  function forceCollideApart(componentGap) {
    let nodes2, radius, radii = new Float64Array(0), push = new Float64Array(0), size = new Float64Array(0);
    const prepare = (q) => {
      q.r = q.data ? radii[q.data.index] : 0;
      for (let i = 0; i < 4; ++i) if (q[i] && q[i].r > q.r) q.r = q[i].r;
    };
    function force() {
      const gap = simulation2.alphaTarget() ? 0 : componentGap;
      radii = Float64Array.from(nodes2, radius);
      const tree = quadtree(nodes2, (d) => d.x + d.vx, (d) => d.y + d.vy).visitAfter(prepare);
      push.fill(0);
      for (const node of nodes2) {
        const ri = radii[node.index], xi = node.x + node.vx, yi = node.y + node.vy;
        tree.visit((q, x0, y0, x1, y1) => {
          const r = ri + q.r + gap;
          if (!q.data) return x0 > xi + r || x1 < xi - r || y0 > yi + r || y1 < yi - r;
          for (let d = q; d; d = d.next) {
            const other = d.data;
            if (other.index <= node.index) continue;
            const apart = gap > 0 && other.component !== node.component, rj = radii[other.index], reach = ri + rj + (apart ? gap : 0);
            let dx = xi - other.x - other.vx || 1e-6, dy = yi - other.y - other.vy, dist = dx * dx + dy * dy;
            if (dist >= reach * reach) continue;
            dist = Math.sqrt(dist);
            dx *= (reach - dist) / dist;
            dy *= (reach - dist) / dist;
            if (apart) {
              push[2 * node.component] += dx;
              push[2 * node.component + 1] += dy;
              push[2 * other.component] -= dx;
              push[2 * other.component + 1] -= dy;
            } else {
              const weight = rj * rj / (ri * ri + rj * rj);
              node.vx += dx * weight;
              node.vy += dy * weight;
              other.vx -= dx * (1 - weight);
              other.vy -= dy * (1 - weight);
            }
          }
          return true;
        });
      }
      for (const node of nodes2) {
        node.vx += push[2 * node.component] / size[node.component];
        node.vy += push[2 * node.component + 1] / size[node.component];
      }
    }
    force.initialize = (n) => {
      nodes2 = n;
    };
    force.radius = (f) => (radius = f, force);
    force.components = (ns, ls) => {
      const index2 = new Map(ns.map((d, i) => [d.id, i])), parent = ns.map((_, i) => i);
      const root2 = (i) => {
        while (parent[i] !== i) i = parent[i] = parent[parent[i]];
        return i;
      };
      ls.forEach((l) => {
        parent[root2(index2.get(l.source.id ?? l.source))] = root2(index2.get(l.target.id ?? l.target));
      });
      const ids = /* @__PURE__ */ new Map();
      ns.forEach((d, i) => {
        const r = root2(i);
        if (!ids.has(r)) ids.set(r, ids.size);
        d.component = ids.get(r);
      });
      size = new Float64Array(ids.size);
      for (const d of ns) size[d.component]++;
      push = new Float64Array(2 * ids.size);
      return force;
    };
    return force;
  }
  function render(data) {
    const incoming = data.entities.map((e) => ({ ...e, id: nodeKey(e.project, e.name) }));
    const nodeSet = new Set(incoming.map((n) => n.id));
    const newLinks = data.relations.map((r) => ({ source: nodeKey(r.project, r.source), target: nodeKey(targetProject(r), r.target), type: r.relation_type })).filter((l) => nodeSet.has(l.source) && nodeSet.has(l.target));
    const connected = connectedIds(data.relations);
    orphans = new Set(incoming.filter((n) => !connected.has(n.id) && n.entity_type !== "project").map((n) => n.id));
    relCount = new Map(incoming.map((n) => [n.id, 0]));
    data.relations.forEach((r) => {
      const source = nodeKey(r.project, r.source), target = nodeKey(targetProject(r), r.target);
      if (relCount.has(source)) relCount.set(source, relCount.get(source) + 1);
      if (relCount.has(target)) relCount.set(target, relCount.get(target) + 1);
    });
    const oldNodeIds = new Set(nodes.map((n) => n.id));
    const oldLinkKeys = new Set(links.map((d) => (d.source.id || d.source) + "-" + (d.target.id || d.target) + "-" + d.type));
    const newLinkKeys = new Set(newLinks.map((d) => d.source + "-" + d.target + "-" + d.type));
    const topologyChanged = incoming.length !== oldNodeIds.size || incoming.some((n) => !oldNodeIds.has(n.id)) || newLinkKeys.size !== oldLinkKeys.size || [...newLinkKeys].some((k2) => !oldLinkKeys.has(k2));
    const oldMap = new Map(nodes.map((n) => [n.id, n]));
    nodes = incoming.map((n) => {
      const old = oldMap.get(n.id);
      if (old) {
        Object.assign(old, { name: n.name, entity_type: n.entity_type, status: n.status, vote_score: n.vote_score });
        return old;
      }
      return n;
    });
    if (topologyChanged || !simulation2) links = newLinks;
    linkSel = linkLayer.selectAll(".link").data(links, (d) => d.source.id || d.source + "-" + (d.target.id || d.target) + "-" + d.type).join("line").attr("class", "link").attr("stroke", LINK_COLOUR).attr("stroke-opacity", LINK_OPACITY);
    labelSel = labelLayer.selectAll(".link-label").data(links, (d) => d.source.id || d.source + "-" + (d.target.id || d.target) + "-" + d.type).join("text").attr("class", "link-label").text((d) => d.type);
    nodeSel = nodeLayer.selectAll(".node").data(nodes, (d) => d.id).join(
      (enter) => {
        const grp = enter.append("g");
        grp.append("circle");
        grp.append("text");
        return grp;
      },
      (update) => update,
      (exit) => exit.remove()
    );
    nodeSel.attr("class", nodeClass).on("click", (_e, d) => selectNode(d));
    nodeSel.select("circle").attr("r", nodeRadius).attr("fill", (d) => TYPE_COLOURS[d.entity_type] || fallbackColour).attr("stroke", (d) => d.status ? statusColours[d.status] || "#30363d" : "#30363d");
    nodeSel.select("text").attr("dx", (d) => 3 + nodeRadius(d)).attr("dy", 4).text((d) => d.name.length > 40 ? d.name.slice(0, 37) + "..." : d.name);
    if (!simulation2) {
      simulation2 = simulation(nodes).force("link", link(links).id((d) => d.id).distance(LINK_DISTANCE).strength(LINK_STRENGTH)).force("charge", manyBody().strength(-120)).force("center", center(width() / 2, height() / 2)).force("x", x(width() / 2).strength(GRAVITY)).force("y", y(height() / 2).strength(GRAVITY)).force("collision", forceCollideApart(COMPONENT_GAP).radius((d) => 5 + nodeRadius(d))).on("tick", ticked).on("end", settled).stop();
      simulation2.force("collision").components(nodes, links);
      setLayoutState("laying-out");
      layoutStart = performance.now();
      layoutFrameId = requestAnimationFrame(layoutOffscreen);
    } else if (topologyChanged) {
      simulation2.nodes(nodes);
      simulation2.force("link").links(links);
      simulation2.force("collision").radius((d) => 5 + nodeRadius(d)).components(nodes, links);
      simulation2.alpha(0.05);
      if (!tickLoop && svg.attr("data-layout") !== "laying-out") simulation2.restart();
    }
    updateZoomExtent();
    labelOrder = nodes.slice().sort((a3, b) => (relCount.get(b.id) || 0) - (relCount.get(a3.id) || 0));
    updateSvgLabels();
    applySearchRings();
    applyDemotedRings();
  }
  function selectNode(d) {
    location.hash = routeTo(d.project, d.name);
  }
  function openEntity(d) {
    selectedNode = nodeKey(d.project, d.name);
    showPanel(d);
    updateSelection();
    const near = /* @__PURE__ */ new Set([selectedNode, ...links.filter(touchesSelection).flatMap((l) => [l.source.id, l.target.id])]);
    refitView = false;
    if (simulation2 && simulation2.alpha() > simulation2.alphaMin()) focusIds = near;
    else fitView(nodes.filter((n) => near.has(n.id)), FIT_MS);
  }
  function setView(map2) {
    if (map2 === mapView) return;
    mapView = map2;
    document.body.classList.toggle("view-map", map2);
    document.body.classList.toggle("view-browse", !map2);
    document.getElementById("map-view").hidden = !map2;
    for (const [id2, on] of [["nav-map", map2], ["nav-browse", !map2]]) {
      if (on) document.getElementById(id2).setAttribute("aria-current", "page");
      else document.getElementById(id2).removeAttribute("aria-current");
    }
    refitView = true;
    stopTickLoop();
    canvasPulses = [];
    if (simulation2) {
      simulation2.stop();
      simulation2 = null;
    }
    setCanvasMode(false);
    if (map2 && currentData) showGraph();
  }
  var egoHops = 1;
  function drawEgo(d) {
    if (!currentData) return;
    renderEgo({
      svg: document.getElementById("ego"),
      caption: document.getElementById("ego-caption"),
      entity: d,
      relations: currentData.relations,
      entities: currentData.entities,
      hops: egoHops,
      onSelect: (name) => {
        location.hash = routeTo(d.project, name);
      }
    });
  }
  document.getElementById("ego-hops").onclick = (e) => {
    const chip = e.target.closest(".chip");
    if (!chip) return;
    egoHops = Number(chip.dataset.hops);
    for (const c2 of document.querySelectorAll("#ego-hops .chip")) c2.setAttribute("aria-pressed", String(c2 === chip));
    if (panelDatum) drawEgo(panelDatum);
  };
  function closePanel() {
    document.body.classList.remove("detail-open");
    panelDatum = null;
    selectedNode = null;
    updateSelection();
    document.getElementById("detail").hidden = true;
    document.getElementById("home").hidden = false;
    renderHome();
  }
  function renderHome() {
    if (!currentData || panelDatum) return;
    const groups = openWork(currentData.entities, shownProject);
    document.getElementById("home").innerHTML = `<h2>Open work</h2>` + (groups.length ? groups.map((g2) => `<h4>${escapeHtml(g2.project)}</h4>` + g2.entities.map((e) => `<div class="work"><a href="${escapeHtml(routeTo(e.project, e.name))}">${escapeHtml(e.name)}</a><span class="sub">${escapeHtml(e.status)} · updated ${escapeHtml((e.updated_at || "").slice(0, 10))}</span></div>`).join("")).join("") : `<p class="work">Nothing in progress or blocked.</p>`);
  }
  var SLOW_DRAW_MS = 20;
  var SLOW_DRAW_SKIP = 2;
  var lastDrawAt = 0;
  var drawGap = 0;
  var drewLastTick = false;
  function ticked() {
    const now2 = performance.now(), useCanvas = nodes.length > LARGE_GRAPH_NODES;
    if (drewLastTick) drawGap = now2 - lastDrawAt > SLOW_DRAW_MS ? SLOW_DRAW_SKIP * (now2 - lastDrawAt) : 0;
    drewLastTick = false;
    setCanvasMode(useCanvas);
    if (!useCanvas) syncSvg();
    else if (now2 - lastDrawAt >= drawGap) {
      drawCanvas();
      lastDrawAt = now2;
      drewLastTick = true;
    }
  }
  function viewOutcode() {
    const w = width(), h = height(), t = viewTransform, pad = 40 + 2 * 25;
    const x0 = -t.x / t.k - pad, y0 = -t.y / t.k - pad, x1 = (w - t.x) / t.k + pad, y1 = (h - t.y) / t.k + pad;
    return (x3, y3) => (x3 < x0 ? 1 : x3 > x1 ? 2 : 0) | (y3 < y0 ? 4 : y3 > y1 ? 8 : 0);
  }
  function labelledNodes(outcode) {
    const t = Math.max(0, Math.log(viewTransform.k / ZOOM_MIN)) / Math.log(ZOOM_MAX / ZOOM_MIN);
    const limit = Math.round(NODE_LABELS_MIN * Math.pow(NODE_LABELS_MAX / NODE_LABELS_MIN, t));
    const k2 = viewTransform.k, scale = Math.max(k2, 1), cellW = LABEL_CELL_WIDTHS * 10 * scale / k2, cellH = LABEL_CELL_HEIGHTS * 10 * scale / k2;
    const u = 10 / Math.min(k2, 1), placed = /* @__PURE__ */ new Map(), bucket = (x3, y3) => Math.floor(x3 / cellW) * 65536 + Math.floor(y3 / cellH);
    const labelWidth = (d) => nodeRadius(d) + 3 + Math.min(d.name.length, 40) * LABEL_CHAR_EM * u;
    const fits = (d) => {
      for (let dx = -2; dx <= 2; dx++) for (let dy = -1; dy <= 1; dy++) {
        if ((placed.get(bucket(d.x + dx * cellW, d.y + dy * cellH)) || []).some((e) => Math.abs(e.y - d.y) < cellH && e.x < d.x + labelWidth(d) && d.x < e.x + labelWidth(e))) return false;
      }
      return true;
    };
    const pick = (candidates, max) => {
      const out = [];
      for (const wasHeld of [true, false]) candidates.forEach((d) => {
        if (heldLabels.has(d.id) !== wasHeld || out.length >= max || !fits(d)) return;
        const key = bucket(d.x, d.y);
        placed.set(key, (placed.get(key) || []).concat(d));
        out.push(d);
      });
      return out;
    };
    const inView = labelOrder.filter((d) => !outcode(d.x, d.y)), isProject = (d) => d.entity_type === "project";
    const projects = pick(inView.filter(isProject), PROJECT_LABELS_MAX), others = inView.filter((d) => !isProject(d));
    const extra = k2 > 1 ? Math.ceil(Math.min(1, (k2 - 1) / (LABEL_ALL_ZOOM - 1)) * Math.max(0, others.length - limit)) : 0;
    const all = pick(others, Math.min(limit + extra, NODE_LABELS_HARD_MAX)).concat(projects);
    heldLabels = new Set(all.map((d) => d.id));
    return all;
  }
  function updateSvgLabels() {
    svg.classed("labels-off", linkLabelsHidden()).classed("gradual-labels", largeGraph()).style("--label-px", largeGraph() ? `${10 / Math.min(viewTransform.k, 1)}px` : null);
    if (!nodeSel || canvasMode) return;
    const outcode = viewOutcode();
    const next = new Set(largeGraph() ? labelledNodes(outcode).map((d) => d.id) : []);
    const changed = new Set([...labelledIds].filter((id2) => !next.has(id2)).concat([...next].filter((id2) => !labelledIds.has(id2))));
    labelledIds = next;
    if (changed.size) nodeSel.filter((d) => changed.has(d.id)).classed("labelled", (d) => next.has(d.id));
  }
  function setCanvasMode(on) {
    if (on === canvasMode) return;
    canvasMode = on;
    canvas.hidden = !on;
    svg.classed("canvas-mode", on);
  }
  svg.on("click.canvas", (e) => {
    const d = canvasMode && nodeUnder(e);
    if (d) selectNode(d);
  });
  var CANVAS_FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif";
  function drawNodeRing(d, r, colour, lineWidth, dash) {
    ctx.beginPath();
    ctx.arc(d.x, d.y, r, 0, 2 * Math.PI);
    ctx.strokeStyle = colour;
    ctx.lineWidth = lineWidth;
    ctx.setLineDash(dash);
    ctx.stroke();
  }
  function drawCanvas() {
    const w = width(), h = height(), dpr = window.devicePixelRatio || 1, t = viewTransform;
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    ctx.translate(t.x, t.y);
    ctx.scale(t.k, t.k);
    const outcode = viewOutcode();
    ctx.globalAlpha = LINK_OPACITY;
    ctx.strokeStyle = LINK_COLOUR;
    ctx.lineWidth = linkPx();
    ctx.setLineDash([]);
    ctx.beginPath();
    links.forEach((l) => {
      if (outcode(l.source.x, l.source.y) & outcode(l.target.x, l.target.y)) return;
      ctx.moveTo(l.source.x, l.source.y);
      ctx.lineTo(l.target.x, l.target.y);
    });
    ctx.stroke();
    ctx.globalAlpha = 1;
    if (selectedNode) {
      ctx.strokeStyle = LINK_HIGHLIGHT;
      ctx.lineWidth = 2 * linkPx();
      ctx.beginPath();
      links.filter(touchesSelection).forEach((l) => {
        ctx.moveTo(l.source.x, l.source.y);
        ctx.lineTo(l.target.x, l.target.y);
      });
      ctx.stroke();
    }
    ctx.textBaseline = "alphabetic";
    if (!linkLabelsHidden()) {
      ctx.font = `9px ${CANVAS_FONT}`;
      ctx.fillStyle = MUTED_COLOUR;
      links.forEach((l) => {
        if (outcode(l.source.x, l.source.y) & outcode(l.target.x, l.target.y)) return;
        ctx.fillText(l.type, (l.source.x + l.target.x) / 2, (l.source.y + l.target.y) / 2);
      });
    }
    const visible = nodes.filter((d) => !outcode(d.x, d.y));
    visible.forEach((d) => {
      const r = nodeRadius(d);
      ctx.globalAlpha = searchRankByName.size && !searchRankByName.has(d.id) ? SEARCH_DIM : 1;
      ctx.beginPath();
      ctx.arc(d.x, d.y, r, 0, 2 * Math.PI);
      ctx.fillStyle = TYPE_COLOURS[d.entity_type] || fallbackColour;
      ctx.fill();
      const demoted = (d.vote_score || 0) < 0;
      if (d.id === selectedNode) drawNodeRing(d, r, "#f0f6fc", 3, []);
      else if (demoted) drawNodeRing(d, r, "#d29922", 1.5, [2, 2]);
      else if (orphans.has(d.id)) drawNodeRing(d, r, "#f85149", 1.5, [4, 2]);
      else drawNodeRing(d, r, d.status ? statusColours[d.status] || "#30363d" : "#30363d", 1.5, []);
      if (demoted) drawNodeRing(d, r + 3, "#d29922", 1.5, [2, 2]);
      if (searchRankByName.has(d.id)) drawNodeRing(d, r + 6, "#58a6ff", 3, []);
    });
    ctx.globalAlpha = 1;
    labelledNodes(outcode).forEach((d) => {
      const project = d.entity_type === "project";
      ctx.font = `${project ? "600 " : ""}${10 / Math.min(t.k, 1)}px ${CANVAS_FONT}`;
      ctx.fillStyle = project ? "#c9d1d9" : "#8b949e";
      ctx.fillText(d.name.length > 40 ? d.name.slice(0, 37) + "..." : d.name, d.x + 3 + nodeRadius(d), d.y + 4);
    });
    drawCanvasPulses();
    ctx.font = `bold 9px ${CANVAS_FONT}`;
    ctx.fillStyle = "#58a6ff";
    visible.forEach((d) => {
      if (searchRankByName.has(d.id)) ctx.fillText(searchRankByName.get(d.id), d.x - (nodeRadius(d) + 14), d.y - (nodeRadius(d) + 6));
    });
  }
  function syncSvg() {
    linkSel.attr("x1", (d) => d.source.x).attr("y1", (d) => d.source.y).attr("x2", (d) => d.target.x).attr("y2", (d) => d.target.y);
    labelSel.attr("x", (d) => (d.source.x + d.target.x) / 2).attr("y", (d) => (d.source.y + d.target.y) / 2);
    nodeSel.attr("transform", (d) => `translate(${d.x},${d.y})`);
  }
  function settled() {
    updateZoomExtent();
    let fit = null;
    const gen = layoutGen;
    if (refitView) {
      refitView = false;
      fit = fitView(nodes, FIT_MS);
    } else if (focusIds) {
      fit = fitView(nodes.filter((n) => focusIds.has(n.id)), FIT_MS);
      focusIds = null;
    }
    if (fit) fit.on("end.layout interrupt.layout cancel.layout", () => {
      if (gen === layoutGen) setLayoutState("settled");
    });
    else setLayoutState("settled");
    if (largeGraph()) drawCanvas();
    else {
      syncSvg();
      updateSvgLabels();
    }
  }
  var layoutFrameId = 0;
  var layoutStart = 0;
  var layoutGen = 0;
  function setLayoutState(state) {
    if (state === "laying-out" || state === null) layoutGen++;
    svg.attr("data-layout", state).attr("aria-busy", state === "laying-out" ? "true" : null);
  }
  function layoutOffscreen() {
    if (!simulation2) return;
    const done = settleLayout(simulation2, LAYOUT_FRAME_MS);
    if (!done && performance.now() - layoutStart < LAYOUT_HIDDEN_MS) {
      layoutFrameId = requestAnimationFrame(layoutOffscreen);
      return;
    }
    setLayoutState("revealed");
    setCanvasMode(largeGraph());
    fitView(nodes, 0);
    if (done) {
      refitView = false;
      settled();
      return;
    }
    if (!largeGraph()) syncSvg();
    simulation2.restart();
  }
  var tickLoop = false;
  var tickFrameId = 0;
  var tickCost = 0;
  var tickAt = 0;
  function stopTickLoop() {
    cancelAnimationFrame(tickFrameId);
    cancelAnimationFrame(layoutFrameId);
    setLayoutState(null);
    tickLoop = false;
  }
  function tickFrame() {
    if (!simulation2) return;
    const start2 = performance.now();
    if (start2 - tickAt >= tickCost / DRAG_TICK_SHARE) {
      simulation2.tick();
      tickAt = start2;
      tickCost = performance.now() - start2;
    }
    if (simulation2.alpha() < simulation2.alphaMin()) {
      tickLoop = false;
      settled();
      return;
    }
    drawCanvas();
    tickFrameId = requestAnimationFrame(tickFrame);
  }
  var dragHeated = false;
  function heatDrag() {
    dragHeated = true;
    simulation2.alphaTarget(0.3);
    if (!largeGraph()) simulation2.restart();
    else if (!tickLoop) {
      simulation2.stop();
      tickLoop = true;
      tickFrameId = requestAnimationFrame(tickFrame);
    }
  }
  function dragStart(e) {
    refitView = false;
    svg.interrupt();
    dragHeated = false;
    e.subject.fx = e.subject.x;
    e.subject.fy = e.subject.y;
  }
  function dragged(e) {
    if (!dragHeated) heatDrag();
    e.subject.fx = e.subject.x = e.x;
    e.subject.fy = e.subject.y = e.y;
  }
  function dragEnd(e) {
    if (!e.active && simulation2 && dragHeated) {
      simulation2.alphaTarget(0);
      if (!tickLoop) simulation2.restart();
    }
    e.subject.fx = null;
    e.subject.fy = null;
  }
  svg.call(drag().container(g.node()).subject((e) => nodeAt(e.x, e.y)).on("start", dragStart).on("drag", dragged).on("end", dragEnd));
  function renderVotes(score) {
    const v = score || 0;
    const colour = v > 0 ? "#3fb950" : v < 0 ? "#f85149" : "#8b949e";
    document.getElementById("p-votes").innerHTML = `Votes: <span style="color:${colour}">${v > 0 ? "+" : ""}${v}</span>`;
  }
  function showPanel(d) {
    panelDatum = d;
    mergeSource = null;
    document.getElementById("p-name").textContent = d.name;
    document.getElementById("p-type").textContent = d.entity_type;
    const sb = document.getElementById("p-status");
    sb.innerHTML = d.status ? `<span class="status-badge" style="border:1px solid ${statusColours[d.status] || "#30363d"}">${escapeHtml(d.status)}</span>` : "";
    document.getElementById("p-created").textContent = d.created_at ? `Created: ${(/* @__PURE__ */ new Date(d.created_at + "Z")).toLocaleString()}` + (d.updated_at && d.updated_at !== d.created_at ? ` | Updated: ${(/* @__PURE__ */ new Date(d.updated_at + "Z")).toLocaleString()}` : "") : "";
    renderVotes(d.vote_score);
    const entityLink = (project, name) => `<a href="${escapeHtml(routeTo(project, name))}">${escapeHtml(name || project)}</a>`;
    document.getElementById("p-project").innerHTML = `in ${entityLink(d.project, "")}`;
    const relations = currentData ? neighbourhood(currentData.relations, d.project, d.name) : [];
    document.getElementById("p-relations").innerHTML = relations.map((g2) => `<h4>${escapeHtml(g2.type)} (${g2.direction === "out" ? "to" : "from"})</h4>` + g2.names.map((n) => entityLink(n.project, n.name)).join("")).join("");
    const paths = pathsByProject[d.project] || [], pathBox = document.getElementById("p-paths");
    pathBox.hidden = !paths.length;
    pathBox.innerHTML = `<summary>On disk (${paths.length})</summary>` + paths.map((p) => `<div class="path">${escapeHtml(p)}</div>`).join("");
    renderObservations(d);
    loadObservations(d);
    document.getElementById("home").hidden = true;
    document.getElementById("detail").hidden = false;
    document.body.classList.add("detail-open");
    drawEgo(d);
  }
  async function loadObservations(d) {
    const version = touchObservations(d);
    try {
      const { observations } = await getJson(`/api/entity?project=${encodeURIComponent(d.project)}&name=${encodeURIComponent(d.name)}`);
      if (d.obsVersion !== version) return;
      d.observations = observations;
      if (panelDatum === d) renderObservations(d);
    } catch {
    }
  }
  function renderObservations(d) {
    const container = document.getElementById("p-obs");
    container.innerHTML = "";
    const obs = d.observations || [];
    obs.forEach((o) => {
      const score = o.vote_score || 0;
      const colour = score > 0 ? "#3fb950" : score < 0 ? "#f85149" : "#8b949e";
      const row = document.createElement("div");
      row.className = "obs" + (o.content_hash === mergeSource ? " armed" : "");
      const text = document.createElement("span");
      text.className = "obs-text";
      text.textContent = o.content;
      const hash = document.createElement("span");
      hash.className = "obs-hash";
      hash.textContent = o.content_hash;
      const from = document.createElement("span");
      from.className = "obs-from " + o.provenance;
      from.textContent = o.provenance;
      const date2 = document.createElement("span");
      date2.className = "obs-date";
      date2.textContent = o.created_at ? (/* @__PURE__ */ new Date(o.created_at + "Z")).toLocaleString() : "";
      const controls = document.createElement("span");
      controls.className = "obs-vote";
      const scoreEl = document.createElement("span");
      scoreEl.className = "obs-score";
      scoreEl.style.color = colour;
      scoreEl.textContent = score > 0 ? `+${score}` : `${score}`;
      const up = document.createElement("button");
      up.className = "obs-btn";
      up.textContent = `+${voteSize()}`;
      const down = document.createElement("button");
      down.className = "obs-btn";
      down.textContent = `-${voteSize()}`;
      up.onclick = () => castObservationVote(o.content_hash, voteSize(), [up, down]);
      down.onclick = () => castObservationVote(o.content_hash, -voteSize(), [up, down]);
      const merge = document.createElement("button");
      merge.className = "obs-btn obs-merge-btn";
      if (o.content_hash === mergeSource) {
        merge.classList.add("armed");
        merge.textContent = "cancel";
        merge.onclick = () => {
          mergeSource = null;
          renderObservations(panelDatum);
        };
      } else if (mergeSource) {
        merge.textContent = "merge into";
        merge.onclick = () => castObservationMerge(o.content_hash, [up, down, merge]);
      } else {
        merge.textContent = "merge";
        merge.onclick = () => {
          mergeSource = o.content_hash;
          renderObservations(panelDatum);
        };
      }
      controls.append(scoreEl, up, down, merge);
      const meta = document.createElement("span");
      meta.className = "obs-meta";
      meta.append(hash, ...o.provenance ? [from] : [], date2, controls);
      row.append(meta, text);
      container.append(row);
    });
  }
  function updateSelection() {
    if (nodeSel) nodeSel.attr("class", nodeClass);
    if (linkSel) linkSel.classed("hl", touchesSelection);
    if (canvasMode) drawCanvas();
  }
  var shownProject = "";
  function setProject(project) {
    document.getElementById("project").value = project;
    if (project === shownProject) return;
    shownProject = project;
    refitView = true;
    stopTickLoop();
    canvasPulses = [];
    if (simulation2) {
      simulation2.stop();
      simulation2 = null;
    }
    setCanvasMode(false);
    updateControlsPath();
    if (currentData) showGraph();
    renderHome();
    runSearch();
  }
  document.getElementById("project").onchange = () => {
    const project = selectedProject();
    document.getElementById("project").value = project;
    location.hash = routeTo(project);
  };
  document.getElementById("refresh").onclick = fetchGraph;
  var PULSE_MS = 1500;
  var RIPPLE_GROW_PX = 55;
  var canvasPulses = [];
  var pulseFrameId = 0;
  function pulseFrame() {
    const now2 = performance.now();
    canvasPulses = canvasPulses.filter((p) => now2 - p.start < PULSE_MS);
    drawCanvas();
    pulseFrameId = canvasPulses.length && canvasMode ? requestAnimationFrame(pulseFrame) : 0;
  }
  function drawCanvasPulses() {
    const now2 = performance.now();
    canvasPulses.forEach((p) => {
      const fade = cubicOut(Math.min(1, (now2 - p.start) / PULSE_MS));
      ctx.globalAlpha = 0.7 * (1 - fade);
      ctx.lineWidth = 2 - 1.5 * fade;
      drawNodeRing(p.d, nodeRadius(p.d) + RIPPLE_GROW_PX * fade, p.colour, ctx.lineWidth, []);
    });
    ctx.globalAlpha = 1;
  }
  function pulseNode(name, ev) {
    const colour = KIND_COLOURS[ev.kind] || fallbackColour;
    if (!nodeSel) return;
    if (canvasMode) {
      for (const d of nodes.filter((d2) => eventMatchesNode(d2, ev, name))) canvasPulses.push({ d, colour, start: performance.now() });
      if (!pulseFrameId) pulseFrameId = requestAnimationFrame(pulseFrame);
      return;
    }
    nodeSel.filter((d) => eventMatchesNode(d, ev, name)).each(function(d) {
      const grp = select(this);
      grp.style("--glow", colour).classed("activity", false);
      this.getBoundingClientRect();
      grp.classed("activity", true);
      setTimeout(() => grp.classed("activity", false), 1500);
      grp.append("circle").attr("class", "ripple").attr("r", nodeRadius(d)).attr("stroke", colour).attr("stroke-width", 2).attr("stroke-opacity", 0.7).transition().duration(1500).ease(cubicOut).attr("r", nodeRadius(d) + 55).attr("stroke-opacity", 0).attr("stroke-width", 0.5).remove();
    });
  }
  function focusOn(events) {
    if (!document.getElementById("follow").checked) return;
    if (Date.now() - lastUserInteract < FOLLOW_COOLDOWN) return;
    const hits = nodes.filter((d) => Number.isFinite(d.x) && Number.isFinite(d.y) && events.some((ev) => ev.entities.some((name) => eventMatchesNode(d, ev, name))));
    if (hits.length) fitView(hits, FIT_MS);
  }
  function fitView(ds, duration) {
    if (!ds.length) return null;
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    ds.forEach((d) => {
      const r = nodeRadius(d) + 30;
      minX = Math.min(minX, d.x - r);
      maxX = Math.max(maxX, d.x + r);
      minY = Math.min(minY, d.y - r);
      maxY = Math.max(maxY, d.y + r);
    });
    const cx = (minX + maxX) / 2, cy = (minY + maxY) / 2;
    const fit = Math.min(width() / Math.max(maxX - minX, 1), height() / Math.max(maxY - minY, 1));
    const k2 = Math.max(zoomMin, Math.min(FOLLOW_SCALE, fit));
    const t = identity2.translate(width() / 2, height() / 2).scale(k2).translate(-cx, -cy);
    if (duration) return svg.transition().duration(duration).ease(cubicOut).call(zoom3.transform, t);
    svg.call(zoom3.transform, t);
    return null;
  }
  initActivity({ onWrite: fetchGraph, onEntity: pulseNode, onEvents: focusOn });
  var searchHits = [];
  var searchRankByName = /* @__PURE__ */ new Map();
  function clearSearchRings() {
    if (nodeSel) nodeSel.classed("search-hit", false);
    nodeLayer.selectAll(".search-ring, .search-badge").remove();
    if (canvasMode) drawCanvas();
  }
  function applySearchRings() {
    clearSearchRings();
    svg.classed("searching", searchRankByName.size > 0);
    if (!nodeSel || !searchRankByName.size) return;
    nodeSel.filter((d) => searchRankByName.has(d.id)).each(function(d) {
      const grp = select(this), r = nodeRadius(d);
      grp.classed("search-hit", true);
      grp.append("circle").attr("class", "search-ring").attr("r", r + 6).attr("stroke-width", 3);
      grp.append("text").attr("class", "search-badge").attr("dx", -(r + 14)).attr("dy", -(r + 6)).text(searchRankByName.get(d.id));
    });
  }
  function applyDemotedRings() {
    if (!nodeSel) return;
    nodeSel.classed("demoted", false);
    nodeLayer.selectAll(".demoted-ring").remove();
    nodeSel.filter((d) => (d.vote_score || 0) < 0).each(function(d) {
      const grp = select(this), r = nodeRadius(d);
      grp.classed("demoted", true);
      grp.append("circle").attr("class", "demoted-ring").attr("r", r + 3).attr("stroke-width", 1.5);
    });
  }
  var STATUSES = CONFIG.statuses;
  var LIST_PAGE = 100;
  var SEARCH_DEBOUNCE_MS = 200;
  var listLimit = LIST_PAGE;
  var listRows = [];
  var searchSeq = 0;
  var searchTimer = 0;
  var searchText = () => document.getElementById("search").value.trim();
  var chipValues = (id2) => new Set([...document.querySelectorAll(`#${id2} .chip[aria-pressed="true"]`)].map((c2) => c2.dataset.value));
  function buildChips(id2, entries, isPressed = /* @__PURE__ */ ((pressed) => (v) => pressed.has(v))(chipValues(id2))) {
    document.getElementById(id2).replaceChildren(...entries.map(([value2, count]) => {
      const chip = Object.assign(document.createElement("button"), { className: "chip", innerHTML: `${escapeHtml(value2)} <span class="n">${count}</span>` });
      chip.dataset.value = value2;
      chip.setAttribute("aria-pressed", String(isPressed(value2)));
      return chip;
    }));
  }
  function renderFacets(source, searching) {
    const inProject = shownProject ? source.filter((e) => e.project === shownProject) : source;
    buildChips("project-chips", facetCounts(source, (e) => [e.project]), (value2) => value2 === shownProject);
    buildChips("type-chips", facetCounts(inProject, (e) => [e.entity_type]));
    const statusCounts = new Map(facetCounts(inProject, (e) => [e.status]));
    buildChips("status-chips", STATUSES.map((status) => [status, statusCounts.get(status) || 0]));
    document.getElementById("provenance-facet").hidden = !searching;
    if (searching) buildChips("provenance-chips", facetCounts(inProject, hitProvenances));
    document.getElementById("clear-facets").hidden = !shownProject && !document.querySelector('#facets .chip[aria-pressed="true"]');
  }
  for (const id2 of ["type-chips", "status-chips", "provenance-chips"]) document.getElementById(id2).onclick = (e) => {
    const chip = e.target.closest(".chip");
    if (!chip) return;
    chip.setAttribute("aria-pressed", String(chip.getAttribute("aria-pressed") !== "true"));
    listLimit = LIST_PAGE;
    renderList();
    document.getElementById(id2).querySelector(`.chip[data-value="${CSS.escape(chip.dataset.value)}"]`)?.focus();
  };
  document.querySelector(".skip").onclick = (e) => {
    e.preventDefault();
    document.getElementById("search").focus();
  };
  document.getElementById("project-chips").onclick = (e) => {
    const chip = e.target.closest(".chip");
    if (chip) location.hash = routeTo(chip.dataset.value === shownProject ? "" : chip.dataset.value);
  };
  document.getElementById("clear-facets").onclick = () => {
    for (const c2 of document.querySelectorAll('#facets .chip[aria-pressed="true"]')) c2.setAttribute("aria-pressed", "false");
    listLimit = LIST_PAGE;
    if (shownProject) location.hash = routeTo("");
    else renderList();
  };
  function renderList() {
    const searching = !!searchText();
    const source = searching ? searchHits : currentData ? currentData.entities.slice().sort((a3, b) => (b.updated_at || "").localeCompare(a3.updated_at || "")) : [];
    renderFacets(source, searching);
    listRows = filterByProvenance(
      filterEntities(source, { project: shownProject, types: chipValues("type-chips"), statuses: chipValues("status-chips") }),
      searching ? chipValues("provenance-chips") : /* @__PURE__ */ new Set()
    );
    const empty2 = document.getElementById("list-empty");
    empty2.hidden = listRows.length > 0;
    empty2.textContent = !currentData && !searching ? "Loading memory..." : searching ? `Nothing matches “${searchText()}”${source.length ? " with these filters" : ""}. Try fewer words, or turn off match all terms.` : "No entities match these filters.";
    document.getElementById("list-summary").textContent = searching ? `${listRows.length} shown, filtered from top ${searchHits.length} matches` : `${listRows.length} entities, newest first`;
    const route = parseRoute(location.hash);
    const shown = listRows.slice(0, listLimit), selected = shown.findIndex((h) => h.project === route.project && h.name === route.name);
    document.getElementById("entity-list").innerHTML = shown.map((h, i) => {
      const snip = searching && h.observations?.[0] ? `<span class="snip">${escapeHtml(h.observations[0].content)}</span>` : "";
      const sub = [h.entity_type, h.project, h.status].filter(Boolean).join(" · ");
      return `<li role="option" tabindex="${i === Math.max(selected, 0) ? 0 : -1}" aria-selected="${i === selected}" data-project="${escapeHtml(h.project)}" data-name="${escapeHtml(h.name)}">` + (h.rank ? `<span class="rank">${h.rank}</span>` : "") + `<span class="nm">${escapeHtml(h.name)}</span><span class="sub">${escapeHtml(sub)}</span>${snip}</li>`;
    }).join("");
    const more = document.getElementById("show-more");
    more.hidden = listRows.length <= listLimit;
    more.textContent = `Show more (${listRows.length - listLimit} left)`;
  }
  document.getElementById("show-more").onclick = () => {
    listLimit += LIST_PAGE;
    renderList();
  };
  function renderResults(hits) {
    searchHits = hits;
    searchRankByName = new Map(hits.map((h) => [nodeKey(h.project, h.name), h.rank]));
    applySearchRings();
    if (canvasMode) drawCanvas();
    listLimit = LIST_PAGE;
    renderList();
  }
  async function runSearch() {
    const q = searchText(), seq = ++searchSeq;
    if (!q) {
      renderResults([]);
      return;
    }
    const params = new URLSearchParams({ q });
    if (shownProject) params.set("project", shownProject);
    if (document.getElementById("search-all").checked) params.set("match_all", "true");
    try {
      const { entities } = await getJson("/api/search?" + params);
      if (seq === searchSeq) renderResults(entities);
    } catch {
    }
  }
  document.getElementById("search").oninput = () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(runSearch, SEARCH_DEBOUNCE_MS);
  };
  document.getElementById("search-all").onchange = runSearch;
  document.getElementById("entity-list").onclick = (e) => {
    const row = e.target.closest("li");
    if (row) location.hash = routeTo(row.dataset.project, row.dataset.name);
  };
  var findEntity = (project, name) => mapView && nodes.find((n) => n.id === nodeKey(project, name)) || currentData?.entities.find((e) => e.project === project && e.name === name);
  function applyRoute() {
    const { project, name, map: map2 } = parseRoute(location.hash);
    setView(!!map2);
    if (!name) {
      setProject(knownProjects.has(project) ? project : "");
      closePanel();
    } else {
      if (shownProject && shownProject !== project) setProject(project);
      const entity = findEntity(project, name);
      if (entity) openEntity(entity);
    }
    renderList();
  }
  window.addEventListener("hashchange", applyRoute);
  var drawer = document.getElementById("drawer");
  var drawerToggle = document.getElementById("drawer-toggle");
  var drawerOpen = () => drawerToggle.getAttribute("aria-expanded") === "true";
  function setDrawer(open) {
    drawer.hidden = !open;
    drawerToggle.setAttribute("aria-expanded", String(open));
    (open ? document.getElementById("drawer-close") : drawerToggle).focus();
  }
  drawerToggle.onclick = () => setDrawer(!drawerOpen());
  document.getElementById("drawer-close").onclick = () => setDrawer(false);
  var listItems = () => [...document.querySelectorAll("#entity-list li")];
  document.addEventListener("keydown", (e) => {
    const target = e.target;
    const typing = target.matches("input, textarea, select");
    if (e.key === "/" && !typing) {
      e.preventDefault();
      if (mapView) {
        location.hash = formatRoute({ project: shownProject, name: "", map: false });
        applyRoute();
      }
      document.getElementById("search").focus();
      return;
    }
    if (!typing && !e.ctrlKey && !e.metaKey && !e.altKey) {
      if (e.key === "a") {
        e.preventDefault();
        setDrawer(!drawerOpen());
        return;
      }
      if (e.key === "m") {
        e.preventDefault();
        location.hash = formatRoute({ project: panelDatum ? panelDatum.project : shownProject, name: panelDatum ? panelDatum.name : "", map: !mapView });
        return;
      }
    }
    if (e.key === "Escape") {
      if (drawerOpen()) setDrawer(false);
      else if (panelDatum) location.hash = routeTo(shownProject);
      else if (typing) target.blur();
      return;
    }
    const inList = target.closest("#entity-list") || target.id === "search";
    if (!inList) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const items = listItems(), next = moveSelection(items.indexOf(target), e.key === "ArrowDown" ? 1 : -1, items.length);
      if (next >= 0) {
        for (const [i, item] of items.entries()) item.tabIndex = i === next ? 0 : -1;
        items[next].focus();
      }
    } else if (e.key === "Enter" && target.matches("#entity-list li")) {
      location.hash = routeTo(target.dataset.project, target.dataset.name);
    }
  });
  initDream({
    onPassChanged: fetchGraph,
    onSelect: (project, name) => {
      location.hash = routeTo(project, name);
    }
  });
  collapsibleCard("usage-trend", fetchUsageTrend);
  collapsibleCard("eval", fetchEval);
  collapsibleCard("dream", fetchDream);
  loadProjects().catch((e) => {
    document.getElementById("status").textContent = "error: " + e.message;
  });
})();
