"use strict";
(() => {
  // node_modules/.pnpm/d3-dispatch@3.0.2/node_modules/d3-dispatch/dist/d3-dispatch.mjs
  var noop = { value: () => {
  } };
  function dispatch() {
    for (var i3 = 0, n2 = arguments.length, _3 = {}, t5; i3 < n2; ++i3) {
      if (!(t5 = arguments[i3] + "") || t5 in _3 || /[\s.]/.test(t5)) throw new Error("illegal type: " + t5);
      _3[t5] = [];
    }
    return new Dispatch(_3);
  }
  function Dispatch(_3) {
    this._ = _3;
  }
  function parseTypenames(typenames, types) {
    return typenames.trim().split(/^|\s+/).map(function(t5) {
      var name = "", i3 = t5.indexOf(".");
      if (i3 >= 0) name = t5.slice(i3 + 1), t5 = t5.slice(0, i3);
      if (t5 && !types.hasOwnProperty(t5)) throw new Error("unknown type: " + t5);
      return { type: t5, name };
    });
  }
  Dispatch.prototype = dispatch.prototype = {
    constructor: Dispatch,
    on: function(typename, callback) {
      var _3 = this._, T2 = parseTypenames(typename + "", _3), t5, i3 = -1, n2 = T2.length;
      if (arguments.length < 2) {
        while (++i3 < n2) if ((t5 = (typename = T2[i3]).type) && (t5 = get(_3[t5], typename.name))) return t5;
        return;
      }
      if (callback != null && typeof callback !== "function") throw new Error("invalid callback: " + callback);
      while (++i3 < n2) {
        if (t5 = (typename = T2[i3]).type) _3[t5] = set(_3[t5], typename.name, callback);
        else if (callback == null) for (t5 in _3) _3[t5] = set(_3[t5], typename.name, null);
      }
      return this;
    },
    copy: function() {
      var copy = {}, _3 = this._;
      for (var t5 in _3) copy[t5] = _3[t5].slice();
      return new Dispatch(copy);
    },
    call: function(type, that) {
      if ((n2 = arguments.length - 2) > 0) for (var args = new Array(n2), i3 = 0, n2, t5; i3 < n2; ++i3) args[i3] = arguments[i3 + 2];
      if (!this._.hasOwnProperty(type)) throw new Error("unknown type: " + type);
      for (t5 = this._[type], i3 = 0, n2 = t5.length; i3 < n2; ++i3) t5[i3].value.apply(that, args);
    },
    apply: function(type, that, args) {
      if (!this._.hasOwnProperty(type)) throw new Error("unknown type: " + type);
      for (var t5 = this._[type], i3 = 0, n2 = t5.length; i3 < n2; ++i3) t5[i3].value.apply(that, args);
    }
  };
  function get(type, name) {
    for (var i3 = 0, n2 = type.length, c4; i3 < n2; ++i3) {
      if ((c4 = type[i3]).name === name) {
        return c4.value;
      }
    }
  }
  function set(type, name, callback) {
    for (var i3 = 0, n2 = type.length; i3 < n2; ++i3) {
      if (type[i3].name === name) {
        type[i3] = noop, type = type.slice(0, i3).concat(type.slice(i3 + 1));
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
    var prefix = name += "", i3 = prefix.indexOf(":");
    if (i3 >= 0 && (prefix = name.slice(0, i3)) !== "xmlns") name = name.slice(i3 + 1);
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
    for (var groups = this._groups, m4 = groups.length, subgroups = new Array(m4), j2 = 0; j2 < m4; ++j2) {
      for (var group = groups[j2], n2 = group.length, subgroup = subgroups[j2] = new Array(n2), node, subnode, i3 = 0; i3 < n2; ++i3) {
        if ((node = group[i3]) && (subnode = select2.call(node, node.__data__, i3, group))) {
          if ("__data__" in node) subnode.__data__ = node.__data__;
          subgroup[i3] = subnode;
        }
      }
    }
    return new Selection(subgroups, this._parents);
  }
  function array(x4) {
    return x4 == null ? [] : Array.isArray(x4) ? x4 : Array.from(x4);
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
    for (var groups = this._groups, m4 = groups.length, subgroups = [], parents = [], j2 = 0; j2 < m4; ++j2) {
      for (var group = groups[j2], n2 = group.length, node, i3 = 0; i3 < n2; ++i3) {
        if (node = group[i3]) {
          subgroups.push(select2.call(node, node.__data__, i3, group));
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
    for (var groups = this._groups, m4 = groups.length, subgroups = new Array(m4), j2 = 0; j2 < m4; ++j2) {
      for (var group = groups[j2], n2 = group.length, subgroup = subgroups[j2] = [], node, i3 = 0; i3 < n2; ++i3) {
        if ((node = group[i3]) && match.call(node, node.__data__, i3, group)) {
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
  function constant(x4) {
    return function() {
      return x4;
    };
  }
  function bindIndex(parent, group, enter, update, exit, data) {
    var i3 = 0, node, groupLength = group.length, dataLength = data.length;
    for (; i3 < dataLength; ++i3) {
      if (node = group[i3]) {
        node.__data__ = data[i3];
        update[i3] = node;
      } else {
        enter[i3] = new EnterNode(parent, data[i3]);
      }
    }
    for (; i3 < groupLength; ++i3) {
      if (node = group[i3]) {
        exit[i3] = node;
      }
    }
  }
  function bindKey(parent, group, enter, update, exit, data, key) {
    var i3, node, nodeByKeyValue = /* @__PURE__ */ new Map(), groupLength = group.length, dataLength = data.length, keyValues = new Array(groupLength), keyValue;
    for (i3 = 0; i3 < groupLength; ++i3) {
      if (node = group[i3]) {
        keyValues[i3] = keyValue = key.call(node, node.__data__, i3, group) + "";
        if (nodeByKeyValue.has(keyValue)) {
          exit[i3] = node;
        } else {
          nodeByKeyValue.set(keyValue, node);
        }
      }
    }
    for (i3 = 0; i3 < dataLength; ++i3) {
      keyValue = key.call(parent, data[i3], i3, data) + "";
      if (node = nodeByKeyValue.get(keyValue)) {
        update[i3] = node;
        node.__data__ = data[i3];
        nodeByKeyValue.delete(keyValue);
      } else {
        enter[i3] = new EnterNode(parent, data[i3]);
      }
    }
    for (i3 = 0; i3 < groupLength; ++i3) {
      if ((node = group[i3]) && nodeByKeyValue.get(keyValues[i3]) === node) {
        exit[i3] = node;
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
    for (var m4 = groups.length, update = new Array(m4), enter = new Array(m4), exit = new Array(m4), j2 = 0; j2 < m4; ++j2) {
      var parent = parents[j2], group = groups[j2], groupLength = group.length, data = arraylike(value2.call(parent, parent && parent.__data__, j2, parents)), dataLength = data.length, enterGroup = enter[j2] = new Array(dataLength), updateGroup = update[j2] = new Array(dataLength), exitGroup = exit[j2] = new Array(groupLength);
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
    for (var groups0 = this._groups, groups1 = selection2._groups, m0 = groups0.length, m1 = groups1.length, m4 = Math.min(m0, m1), merges = new Array(m0), j2 = 0; j2 < m4; ++j2) {
      for (var group0 = groups0[j2], group1 = groups1[j2], n2 = group0.length, merge = merges[j2] = new Array(n2), node, i3 = 0; i3 < n2; ++i3) {
        if (node = group0[i3] || group1[i3]) {
          merge[i3] = node;
        }
      }
    }
    for (; j2 < m0; ++j2) {
      merges[j2] = groups0[j2];
    }
    return new Selection(merges, this._parents);
  }
  function selection_order() {
    for (var groups = this._groups, j2 = -1, m4 = groups.length; ++j2 < m4; ) {
      for (var group = groups[j2], i3 = group.length - 1, next = group[i3], node; --i3 >= 0; ) {
        if (node = group[i3]) {
          if (next && node.compareDocumentPosition(next) ^ 4) next.parentNode.insertBefore(node, next);
          next = node;
        }
      }
    }
    return this;
  }
  function selection_sort(compare) {
    if (!compare) compare = ascending;
    function compareNode(a6, b) {
      return a6 && b ? compare(a6.__data__, b.__data__) : !a6 - !b;
    }
    for (var groups = this._groups, m4 = groups.length, sortgroups = new Array(m4), j2 = 0; j2 < m4; ++j2) {
      for (var group = groups[j2], n2 = group.length, sortgroup = sortgroups[j2] = new Array(n2), node, i3 = 0; i3 < n2; ++i3) {
        if (node = group[i3]) {
          sortgroup[i3] = node;
        }
      }
      sortgroup.sort(compareNode);
    }
    return new Selection(sortgroups, this._parents).order();
  }
  function ascending(a6, b) {
    return a6 < b ? -1 : a6 > b ? 1 : a6 >= b ? 0 : NaN;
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
    for (var groups = this._groups, j2 = 0, m4 = groups.length; j2 < m4; ++j2) {
      for (var group = groups[j2], i3 = 0, n2 = group.length; i3 < n2; ++i3) {
        var node = group[i3];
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
    for (var groups = this._groups, j2 = 0, m4 = groups.length; j2 < m4; ++j2) {
      for (var group = groups[j2], i3 = 0, n2 = group.length, node; i3 < n2; ++i3) {
        if (node = group[i3]) callback.call(node, node.__data__, i3, group);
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
      var v3 = value2.apply(this, arguments);
      if (v3 == null) this.removeAttribute(name);
      else this.setAttribute(name, v3);
    };
  }
  function attrFunctionNS(fullname, value2) {
    return function() {
      var v3 = value2.apply(this, arguments);
      if (v3 == null) this.removeAttributeNS(fullname.space, fullname.local);
      else this.setAttributeNS(fullname.space, fullname.local, v3);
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
      var v3 = value2.apply(this, arguments);
      if (v3 == null) this.style.removeProperty(name);
      else this.style.setProperty(name, v3, priority);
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
      var v3 = value2.apply(this, arguments);
      if (v3 == null) delete this[name];
      else this[name] = v3;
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
      var i3 = this._names.indexOf(name);
      if (i3 < 0) {
        this._names.push(name);
        this._node.setAttribute("class", this._names.join(" "));
      }
    },
    remove: function(name) {
      var i3 = this._names.indexOf(name);
      if (i3 >= 0) {
        this._names.splice(i3, 1);
        this._node.setAttribute("class", this._names.join(" "));
      }
    },
    contains: function(name) {
      return this._names.indexOf(name) >= 0;
    }
  };
  function classedAdd(node, names) {
    var list = classList(node), i3 = -1, n2 = names.length;
    while (++i3 < n2) list.add(names[i3]);
  }
  function classedRemove(node, names) {
    var list = classList(node), i3 = -1, n2 = names.length;
    while (++i3 < n2) list.remove(names[i3]);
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
      var list = classList(this.node()), i3 = -1, n2 = names.length;
      while (++i3 < n2) if (!list.contains(names[i3])) return false;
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
      var v3 = value2.apply(this, arguments);
      this.textContent = v3 == null ? "" : v3;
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
      var v3 = value2.apply(this, arguments);
      this.innerHTML = v3 == null ? "" : v3;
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
    return typenames.trim().split(/^|\s+/).map(function(t5) {
      var name = "", i3 = t5.indexOf(".");
      if (i3 >= 0) name = t5.slice(i3 + 1), t5 = t5.slice(0, i3);
      return { type: t5, name };
    });
  }
  function onRemove(typename) {
    return function() {
      var on = this.__on;
      if (!on) return;
      for (var j2 = 0, i3 = -1, m4 = on.length, o4; j2 < m4; ++j2) {
        if (o4 = on[j2], (!typename.type || o4.type === typename.type) && o4.name === typename.name) {
          this.removeEventListener(o4.type, o4.listener, o4.options);
        } else {
          on[++i3] = o4;
        }
      }
      if (++i3) on.length = i3;
      else delete this.__on;
    };
  }
  function onAdd(typename, value2, options) {
    return function() {
      var on = this.__on, o4, listener = contextListener(value2);
      if (on) for (var j2 = 0, m4 = on.length; j2 < m4; ++j2) {
        if ((o4 = on[j2]).type === typename.type && o4.name === typename.name) {
          this.removeEventListener(o4.type, o4.listener, o4.options);
          this.addEventListener(o4.type, o4.listener = listener, o4.options = options);
          o4.value = value2;
          return;
        }
      }
      this.addEventListener(typename.type, listener, options);
      o4 = { type: typename.type, name: typename.name, value: value2, listener, options };
      if (!on) this.__on = [o4];
      else on.push(o4);
    };
  }
  function selection_on(typename, value2, options) {
    var typenames = parseTypenames2(typename + ""), i3, n2 = typenames.length, t5;
    if (arguments.length < 2) {
      var on = this.node().__on;
      if (on) for (var j2 = 0, m4 = on.length, o4; j2 < m4; ++j2) {
        for (i3 = 0, o4 = on[j2]; i3 < n2; ++i3) {
          if ((t5 = typenames[i3]).type === o4.type && t5.name === o4.name) {
            return o4.value;
          }
        }
      }
      return;
    }
    on = value2 ? onAdd : onRemove;
    for (i3 = 0; i3 < n2; ++i3) this.each(on(typenames[i3], value2, options));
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
    for (var groups = this._groups, j2 = 0, m4 = groups.length; j2 < m4; ++j2) {
      for (var group = groups[j2], i3 = 0, n2 = group.length, node; i3 < n2; ++i3) {
        if (node = group[i3]) yield node;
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
  var constant2 = (x4) => () => x4;
  function DragEvent(type, {
    sourceEvent: sourceEvent2,
    subject,
    target,
    identifier,
    active,
    x: x4,
    y: y5,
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
      x: { value: x4, enumerable: true, configurable: true },
      y: { value: y5, enumerable: true, configurable: true },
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
  function defaultSubject(event, d3) {
    return d3 == null ? { x: event.x, y: event.y } : d3;
  }
  function defaultTouchable() {
    return navigator.maxTouchPoints || "ontouchstart" in this;
  }
  function drag() {
    var filter2 = defaultFilter, container = defaultContainer, subject = defaultSubject, touchable = defaultTouchable, gestures = {}, listeners = dispatch("start", "drag", "end"), active = 0, mousedownx, mousedowny, mousemoving, touchending, clickDistance2 = 0;
    function drag2(selection2) {
      selection2.on("mousedown.drag", mousedowned).filter(touchable).on("touchstart.drag", touchstarted).on("touchmove.drag", touchmoved, nonpassive).on("touchend.drag touchcancel.drag", touchended).style("touch-action", "none").style("-webkit-tap-highlight-color", "rgba(0,0,0,0)");
    }
    function mousedowned(event, d3) {
      if (touchending || !filter2.call(this, event, d3)) return;
      var gesture = beforestart(this, container.call(this, event, d3), event, d3, "mouse");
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
    function touchstarted(event, d3) {
      if (!filter2.call(this, event, d3)) return;
      var touches = event.changedTouches, c4 = container.call(this, event, d3), n2 = touches.length, i3, gesture;
      for (i3 = 0; i3 < n2; ++i3) {
        if (gesture = beforestart(this, c4, event, d3, touches[i3].identifier, touches[i3])) {
          nopropagation(event);
          gesture("start", event, touches[i3]);
        }
      }
    }
    function touchmoved(event) {
      var touches = event.changedTouches, n2 = touches.length, i3, gesture;
      for (i3 = 0; i3 < n2; ++i3) {
        if (gesture = gestures[touches[i3].identifier]) {
          noevent(event);
          gesture("drag", event, touches[i3]);
        }
      }
    }
    function touchended(event) {
      var touches = event.changedTouches, n2 = touches.length, i3, gesture;
      if (touchending) clearTimeout(touchending);
      touchending = setTimeout(function() {
        touchending = null;
      }, 500);
      for (i3 = 0; i3 < n2; ++i3) {
        if (gesture = gestures[touches[i3].identifier]) {
          nopropagation(event);
          gesture("end", event, touches[i3]);
        }
      }
    }
    function beforestart(that, container2, event, d3, identifier, touch) {
      var dispatch2 = listeners.copy(), p3 = pointer(touch || event, container2), dx, dy, s4;
      if ((s4 = subject.call(that, new DragEvent("beforestart", {
        sourceEvent: event,
        target: drag2,
        identifier,
        active,
        x: p3[0],
        y: p3[1],
        dx: 0,
        dy: 0,
        dispatch: dispatch2
      }), d3)) == null) return;
      dx = s4.x - p3[0] || 0;
      dy = s4.y - p3[1] || 0;
      return function gesture(type, event2, touch2) {
        var p0 = p3, n2;
        switch (type) {
          case "start":
            gestures[identifier] = gesture, n2 = active++;
            break;
          case "end":
            delete gestures[identifier], --active;
          // falls through
          case "drag":
            p3 = pointer(touch2 || event2, container2), n2 = active;
            break;
        }
        dispatch2.call(
          type,
          that,
          new DragEvent(type, {
            sourceEvent: event2,
            subject: s4,
            target: drag2,
            identifier,
            active: n2,
            x: p3[0] + dx,
            y: p3[1] + dy,
            dx: p3[0] - p0[0],
            dy: p3[1] - p0[1],
            dispatch: dispatch2
          }),
          d3
        );
      };
    }
    drag2.filter = function(_3) {
      return arguments.length ? (filter2 = typeof _3 === "function" ? _3 : constant2(!!_3), drag2) : filter2;
    };
    drag2.container = function(_3) {
      return arguments.length ? (container = typeof _3 === "function" ? _3 : constant2(_3), drag2) : container;
    };
    drag2.subject = function(_3) {
      return arguments.length ? (subject = typeof _3 === "function" ? _3 : constant2(_3), drag2) : subject;
    };
    drag2.touchable = function(_3) {
      return arguments.length ? (touchable = typeof _3 === "function" ? _3 : constant2(!!_3), drag2) : touchable;
    };
    drag2.on = function() {
      var value2 = listeners.on.apply(listeners, arguments);
      return value2 === listeners ? drag2 : value2;
    };
    drag2.clickDistance = function(_3) {
      return arguments.length ? (clickDistance2 = (_3 = +_3) * _3, drag2) : Math.sqrt(clickDistance2);
    };
    return drag2;
  }

  // node_modules/.pnpm/d3-ease@3.0.2/node_modules/d3-ease/dist/d3-ease.mjs
  function cubicOut(t5) {
    return --t5 * t5 * t5 + 1;
  }
  function cubicInOut(t5) {
    return ((t5 *= 2) <= 1 ? t5 * t5 * t5 : (t5 -= 2) * t5 * t5 + 2) / 2;
  }
  var exponent = 3;
  var polyIn = (function custom(e3) {
    e3 = +e3;
    function polyIn2(t5) {
      return Math.pow(t5, e3);
    }
    polyIn2.exponent = custom;
    return polyIn2;
  })(exponent);
  var polyOut = (function custom2(e3) {
    e3 = +e3;
    function polyOut2(t5) {
      return 1 - Math.pow(1 - t5, e3);
    }
    polyOut2.exponent = custom2;
    return polyOut2;
  })(exponent);
  var polyInOut = (function custom3(e3) {
    e3 = +e3;
    function polyInOut2(t5) {
      return ((t5 *= 2) <= 1 ? Math.pow(t5, e3) : 2 - Math.pow(2 - t5, e3)) / 2;
    }
    polyInOut2.exponent = custom3;
    return polyInOut2;
  })(exponent);
  var pi = Math.PI;
  var halfPi = pi / 2;
  function tpmt(x4) {
    return (Math.pow(2, -10 * x4) - 9765625e-10) * 1.0009775171065494;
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
  var backIn = (function custom4(s4) {
    s4 = +s4;
    function backIn2(t5) {
      return (t5 = +t5) * t5 * (s4 * (t5 - 1) + t5);
    }
    backIn2.overshoot = custom4;
    return backIn2;
  })(overshoot);
  var backOut = (function custom5(s4) {
    s4 = +s4;
    function backOut2(t5) {
      return --t5 * t5 * ((t5 + 1) * s4 + t5) + 1;
    }
    backOut2.overshoot = custom5;
    return backOut2;
  })(overshoot);
  var backInOut = (function custom6(s4) {
    s4 = +s4;
    function backInOut2(t5) {
      return ((t5 *= 2) < 1 ? t5 * t5 * ((s4 + 1) * t5 - s4) : (t5 -= 2) * t5 * ((s4 + 1) * t5 + s4) + 2) / 2;
    }
    backInOut2.overshoot = custom6;
    return backInOut2;
  })(overshoot);
  var tau = 2 * Math.PI;
  var amplitude = 1;
  var period = 0.3;
  var elasticIn = (function custom7(a6, p3) {
    var s4 = Math.asin(1 / (a6 = Math.max(1, a6))) * (p3 /= tau);
    function elasticIn2(t5) {
      return a6 * tpmt(- --t5) * Math.sin((s4 - t5) / p3);
    }
    elasticIn2.amplitude = function(a7) {
      return custom7(a7, p3 * tau);
    };
    elasticIn2.period = function(p4) {
      return custom7(a6, p4);
    };
    return elasticIn2;
  })(amplitude, period);
  var elasticOut = (function custom8(a6, p3) {
    var s4 = Math.asin(1 / (a6 = Math.max(1, a6))) * (p3 /= tau);
    function elasticOut2(t5) {
      return 1 - a6 * tpmt(t5 = +t5) * Math.sin((t5 + s4) / p3);
    }
    elasticOut2.amplitude = function(a7) {
      return custom8(a7, p3 * tau);
    };
    elasticOut2.period = function(p4) {
      return custom8(a6, p4);
    };
    return elasticOut2;
  })(amplitude, period);
  var elasticInOut = (function custom9(a6, p3) {
    var s4 = Math.asin(1 / (a6 = Math.max(1, a6))) * (p3 /= tau);
    function elasticInOut2(t5) {
      return ((t5 = t5 * 2 - 1) < 0 ? a6 * tpmt(-t5) * Math.sin((s4 - t5) / p3) : 2 - a6 * tpmt(t5) * Math.sin((s4 + t5) / p3)) / 2;
    }
    elasticInOut2.amplitude = function(a7) {
      return custom9(a7, p3 * tau);
    };
    elasticInOut2.period = function(p4) {
      return custom9(a6, p4);
    };
    return elasticInOut2;
  })(amplitude, period);

  // node_modules/.pnpm/d3-quadtree@3.0.2/node_modules/d3-quadtree/dist/d3-quadtree.mjs
  function tree_add(d3) {
    const x4 = +this._x.call(null, d3), y5 = +this._y.call(null, d3);
    return add(this.cover(x4, y5), x4, y5, d3);
  }
  function add(tree, x4, y5, d3) {
    if (isNaN(x4) || isNaN(y5)) return tree;
    var parent, node = tree._root, leaf = { data: d3 }, x0 = tree._x0, y0 = tree._y0, x1 = tree._x1, y1 = tree._y1, xm, ym, xp, yp, right, bottom, i3, j2;
    if (!node) return tree._root = leaf, tree;
    while (node.length) {
      if (right = x4 >= (xm = (x0 + x1) / 2)) x0 = xm;
      else x1 = xm;
      if (bottom = y5 >= (ym = (y0 + y1) / 2)) y0 = ym;
      else y1 = ym;
      if (parent = node, !(node = node[i3 = bottom << 1 | right])) return parent[i3] = leaf, tree;
    }
    xp = +tree._x.call(null, node.data);
    yp = +tree._y.call(null, node.data);
    if (x4 === xp && y5 === yp) return leaf.next = node, parent ? parent[i3] = leaf : tree._root = leaf, tree;
    do {
      parent = parent ? parent[i3] = new Array(4) : tree._root = new Array(4);
      if (right = x4 >= (xm = (x0 + x1) / 2)) x0 = xm;
      else x1 = xm;
      if (bottom = y5 >= (ym = (y0 + y1) / 2)) y0 = ym;
      else y1 = ym;
    } while ((i3 = bottom << 1 | right) === (j2 = (yp >= ym) << 1 | xp >= xm));
    return parent[j2] = node, parent[i3] = leaf, tree;
  }
  function addAll(data) {
    if (!Array.isArray(data)) data = Array.from(data);
    const n2 = data.length;
    const xz = new Float64Array(n2);
    const yz = new Float64Array(n2);
    let x0 = Infinity, y0 = x0, x1 = -x0, y1 = x1;
    for (let i3 = 0, d3, x4, y5; i3 < n2; ++i3) {
      if (isNaN(x4 = +this._x.call(null, d3 = data[i3])) || isNaN(y5 = +this._y.call(null, d3))) {
        xz[i3] = NaN;
        continue;
      }
      xz[i3] = x4;
      yz[i3] = y5;
      if (x4 < x0) x0 = x4;
      if (x4 > x1) x1 = x4;
      if (y5 < y0) y0 = y5;
      if (y5 > y1) y1 = y5;
    }
    if (x0 > x1 || y0 > y1) return this;
    this.cover(x0, y0).cover(x1, y1);
    for (let i3 = 0; i3 < n2; ++i3) {
      add(this, xz[i3], yz[i3], data[i3]);
    }
    return this;
  }
  function tree_cover(x4, y5) {
    if (isNaN(x4 = +x4) || isNaN(y5 = +y5)) return this;
    var x0 = this._x0, y0 = this._y0, x1 = this._x1, y1 = this._y1;
    if (isNaN(x0)) {
      x1 = (x0 = Math.floor(x4)) + 1;
      y1 = (y0 = Math.floor(y5)) + 1;
    } else {
      var z3 = x1 - x0 || 1, node = this._root, parent, i3;
      while (x0 > x4 || x4 >= x1 || y0 > y5 || y5 >= y1) {
        i3 = (y5 < y0) << 1 | x4 < x0;
        parent = new Array(4), parent[i3] = node, node = parent, z3 *= 2;
        switch (i3) {
          case 0:
            x1 = x0 + z3, y1 = y0 + z3;
            break;
          case 1:
            x0 = x1 - z3, y1 = y0 + z3;
            break;
          case 2:
            x1 = x0 + z3, y0 = y1 - z3;
            break;
          case 3:
            x0 = x1 - z3, y0 = y1 - z3;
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
  function tree_extent(_3) {
    return arguments.length ? this.cover(+_3[0][0], +_3[0][1]).cover(+_3[1][0], +_3[1][1]) : isNaN(this._x0) ? void 0 : [[this._x0, this._y0], [this._x1, this._y1]];
  }
  function Quad(node, x0, y0, x1, y1) {
    this.node = node;
    this.x0 = x0;
    this.y0 = y0;
    this.x1 = x1;
    this.y1 = y1;
  }
  function tree_find(x4, y5, radius) {
    var data, x0 = this._x0, y0 = this._y0, x1, y1, x22, y22, x32 = this._x1, y32 = this._y1, quads = [], node = this._root, q2, i3;
    if (node) quads.push(new Quad(node, x0, y0, x32, y32));
    if (radius == null) radius = Infinity;
    else {
      x0 = x4 - radius, y0 = y5 - radius;
      x32 = x4 + radius, y32 = y5 + radius;
      radius *= radius;
    }
    while (q2 = quads.pop()) {
      if (!(node = q2.node) || (x1 = q2.x0) > x32 || (y1 = q2.y0) > y32 || (x22 = q2.x1) < x0 || (y22 = q2.y1) < y0) continue;
      if (node.length) {
        var xm = (x1 + x22) / 2, ym = (y1 + y22) / 2;
        quads.push(
          new Quad(node[3], xm, ym, x22, y22),
          new Quad(node[2], x1, ym, xm, y22),
          new Quad(node[1], xm, y1, x22, ym),
          new Quad(node[0], x1, y1, xm, ym)
        );
        if (i3 = (y5 >= ym) << 1 | x4 >= xm) {
          q2 = quads[quads.length - 1];
          quads[quads.length - 1] = quads[quads.length - 1 - i3];
          quads[quads.length - 1 - i3] = q2;
        }
      } else {
        var dx = x4 - +this._x.call(null, node.data), dy = y5 - +this._y.call(null, node.data), d22 = dx * dx + dy * dy;
        if (d22 < radius) {
          var d3 = Math.sqrt(radius = d22);
          x0 = x4 - d3, y0 = y5 - d3;
          x32 = x4 + d3, y32 = y5 + d3;
          data = node.data;
        }
      }
    }
    return data;
  }
  function tree_remove(d3) {
    if (isNaN(x4 = +this._x.call(null, d3)) || isNaN(y5 = +this._y.call(null, d3))) return this;
    var parent, node = this._root, retainer, previous, next, x0 = this._x0, y0 = this._y0, x1 = this._x1, y1 = this._y1, x4, y5, xm, ym, right, bottom, i3, j2;
    if (!node) return this;
    if (node.length) while (true) {
      if (right = x4 >= (xm = (x0 + x1) / 2)) x0 = xm;
      else x1 = xm;
      if (bottom = y5 >= (ym = (y0 + y1) / 2)) y0 = ym;
      else y1 = ym;
      if (!(parent = node, node = node[i3 = bottom << 1 | right])) return this;
      if (!node.length) break;
      if (parent[i3 + 1 & 3] || parent[i3 + 2 & 3] || parent[i3 + 3 & 3]) retainer = parent, j2 = i3;
    }
    while (node.data !== d3) if (!(previous = node, node = node.next)) return this;
    if (next = node.next) delete node.next;
    if (previous) return next ? previous.next = next : delete previous.next, this;
    if (!parent) return this._root = next, this;
    next ? parent[i3] = next : delete parent[i3];
    if ((node = parent[0] || parent[1] || parent[2] || parent[3]) && node === (parent[3] || parent[2] || parent[1] || parent[0]) && !node.length) {
      if (retainer) retainer[j2] = node;
      else this._root = node;
    }
    return this;
  }
  function removeAll(data) {
    for (var i3 = 0, n2 = data.length; i3 < n2; ++i3) this.remove(data[i3]);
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
    var quads = [], q2, node = this._root, child, x0, y0, x1, y1;
    if (node) quads.push(new Quad(node, this._x0, this._y0, this._x1, this._y1));
    while (q2 = quads.pop()) {
      if (!callback(node = q2.node, x0 = q2.x0, y0 = q2.y0, x1 = q2.x1, y1 = q2.y1) && node.length) {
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
    var quads = [], next = [], q2;
    if (this._root) quads.push(new Quad(this._root, this._x0, this._y0, this._x1, this._y1));
    while (q2 = quads.pop()) {
      var node = q2.node;
      if (node.length) {
        var child, x0 = q2.x0, y0 = q2.y0, x1 = q2.x1, y1 = q2.y1, xm = (x0 + x1) / 2, ym = (y0 + y1) / 2;
        if (child = node[0]) quads.push(new Quad(child, x0, y0, xm, ym));
        if (child = node[1]) quads.push(new Quad(child, xm, y0, x1, ym));
        if (child = node[2]) quads.push(new Quad(child, x0, ym, xm, y1));
        if (child = node[3]) quads.push(new Quad(child, xm, ym, x1, y1));
      }
      next.push(q2);
    }
    while (q2 = next.pop()) {
      callback(q2.node, q2.x0, q2.y0, q2.x1, q2.y1);
    }
    return this;
  }
  function defaultX(d3) {
    return d3[0];
  }
  function tree_x(_3) {
    return arguments.length ? (this._x = _3, this) : this._x;
  }
  function defaultY(d3) {
    return d3[1];
  }
  function tree_y(_3) {
    return arguments.length ? (this._y = _3, this) : this._y;
  }
  function quadtree(nodes2, x4, y5) {
    var tree = new Quadtree(x4 == null ? defaultX : x4, y5 == null ? defaultY : y5, NaN, NaN, NaN, NaN);
    return nodes2 == null ? tree : tree.addAll(nodes2);
  }
  function Quadtree(x4, y5, x0, y0, x1, y1) {
    this._x = x4;
    this._y = y5;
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
      for (var i3 = 0; i3 < 4; ++i3) {
        if (child = node.source[i3]) {
          if (child.length) nodes2.push({ source: child, target: node.target[i3] = new Array(4) });
          else node.target[i3] = leaf_copy(child);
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
  var setFrame = typeof window === "object" && window.requestAnimationFrame ? window.requestAnimationFrame.bind(window) : function(f4) {
    setTimeout(f4, 17);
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
    var t5 = new Timer();
    t5.restart(callback, delay, time);
    return t5;
  }
  function timerFlush() {
    now();
    ++frame;
    var t5 = taskHead, e3;
    while (t5) {
      if ((e3 = clockNow - t5._time) >= 0) t5._call.call(void 0, e3);
      t5 = t5._next;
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
    var t5 = new Timer();
    delay = delay == null ? 0 : +delay;
    t5.restart((elapsed) => {
      t5.stop();
      callback(elapsed + delay);
    }, delay, time);
    return t5;
  }

  // node_modules/.pnpm/d3-force@3.0.1/node_modules/d3-force/dist/d3-force.mjs
  function center(x4, y5) {
    var nodes2, strength = 1;
    if (x4 == null) x4 = 0;
    if (y5 == null) y5 = 0;
    function force() {
      var i3, n2 = nodes2.length, node, sx = 0, sy = 0;
      for (i3 = 0; i3 < n2; ++i3) {
        node = nodes2[i3], sx += node.x, sy += node.y;
      }
      for (sx = (sx / n2 - x4) * strength, sy = (sy / n2 - y5) * strength, i3 = 0; i3 < n2; ++i3) {
        node = nodes2[i3], node.x -= sx, node.y -= sy;
      }
    }
    force.initialize = function(_3) {
      nodes2 = _3;
    };
    force.x = function(_3) {
      return arguments.length ? (x4 = +_3, force) : x4;
    };
    force.y = function(_3) {
      return arguments.length ? (y5 = +_3, force) : y5;
    };
    force.strength = function(_3) {
      return arguments.length ? (strength = +_3, force) : strength;
    };
    return force;
  }
  function constant3(x4) {
    return function() {
      return x4;
    };
  }
  function jiggle(random) {
    return (random() - 0.5) * 1e-6;
  }
  function x$2(d3) {
    return d3.x + d3.vx;
  }
  function y$2(d3) {
    return d3.y + d3.vy;
  }
  function collide(radius) {
    var nodes2, radii, random, strength = 1, iterations = 1;
    if (typeof radius !== "function") radius = constant3(radius == null ? 1 : +radius);
    function force() {
      var i3, n2 = nodes2.length, tree, node, xi, yi, ri, ri2;
      for (var k4 = 0; k4 < iterations; ++k4) {
        tree = quadtree(nodes2, x$2, y$2).visitAfter(prepare);
        for (i3 = 0; i3 < n2; ++i3) {
          node = nodes2[i3];
          ri = radii[node.index], ri2 = ri * ri;
          xi = node.x + node.vx;
          yi = node.y + node.vy;
          tree.visit(apply);
        }
      }
      function apply(quad, x0, y0, x1, y1) {
        var data = quad.data, rj = quad.r, r3 = ri + rj;
        if (data) {
          if (data.index > node.index) {
            var x4 = xi - data.x - data.vx, y5 = yi - data.y - data.vy, l3 = x4 * x4 + y5 * y5;
            if (l3 < r3 * r3) {
              if (x4 === 0) x4 = jiggle(random), l3 += x4 * x4;
              if (y5 === 0) y5 = jiggle(random), l3 += y5 * y5;
              l3 = (r3 - (l3 = Math.sqrt(l3))) / l3 * strength;
              node.vx += (x4 *= l3) * (r3 = (rj *= rj) / (ri2 + rj));
              node.vy += (y5 *= l3) * r3;
              data.vx -= x4 * (r3 = 1 - r3);
              data.vy -= y5 * r3;
            }
          }
          return;
        }
        return x0 > xi + r3 || x1 < xi - r3 || y0 > yi + r3 || y1 < yi - r3;
      }
    }
    function prepare(quad) {
      if (quad.data) return quad.r = radii[quad.data.index];
      for (var i3 = quad.r = 0; i3 < 4; ++i3) {
        if (quad[i3] && quad[i3].r > quad.r) {
          quad.r = quad[i3].r;
        }
      }
    }
    function initialize() {
      if (!nodes2) return;
      var i3, n2 = nodes2.length, node;
      radii = new Array(n2);
      for (i3 = 0; i3 < n2; ++i3) node = nodes2[i3], radii[node.index] = +radius(node, i3, nodes2);
    }
    force.initialize = function(_nodes, _random) {
      nodes2 = _nodes;
      random = _random;
      initialize();
    };
    force.iterations = function(_3) {
      return arguments.length ? (iterations = +_3, force) : iterations;
    };
    force.strength = function(_3) {
      return arguments.length ? (strength = +_3, force) : strength;
    };
    force.radius = function(_3) {
      return arguments.length ? (radius = typeof _3 === "function" ? _3 : constant3(+_3), initialize(), force) : radius;
    };
    return force;
  }
  function index(d3) {
    return d3.index;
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
      for (var k4 = 0, n2 = links2.length; k4 < iterations; ++k4) {
        for (var i3 = 0, link2, source, target, x4, y5, l3, b; i3 < n2; ++i3) {
          link2 = links2[i3], source = link2.source, target = link2.target;
          x4 = target.x + target.vx - source.x - source.vx || jiggle(random);
          y5 = target.y + target.vy - source.y - source.vy || jiggle(random);
          l3 = Math.sqrt(x4 * x4 + y5 * y5);
          l3 = (l3 - distances[i3]) / l3 * alpha * strengths[i3];
          x4 *= l3, y5 *= l3;
          target.vx -= x4 * (b = bias[i3]);
          target.vy -= y5 * b;
          source.vx += x4 * (b = 1 - b);
          source.vy += y5 * b;
        }
      }
    }
    function initialize() {
      if (!nodes2) return;
      var i3, n2 = nodes2.length, m4 = links2.length, nodeById = new Map(nodes2.map((d3, i4) => [id2(d3, i4, nodes2), d3])), link2;
      for (i3 = 0, count = new Array(n2); i3 < m4; ++i3) {
        link2 = links2[i3], link2.index = i3;
        if (typeof link2.source !== "object") link2.source = find2(nodeById, link2.source);
        if (typeof link2.target !== "object") link2.target = find2(nodeById, link2.target);
        count[link2.source.index] = (count[link2.source.index] || 0) + 1;
        count[link2.target.index] = (count[link2.target.index] || 0) + 1;
      }
      for (i3 = 0, bias = new Array(m4); i3 < m4; ++i3) {
        link2 = links2[i3], bias[i3] = count[link2.source.index] / (count[link2.source.index] + count[link2.target.index]);
      }
      strengths = new Array(m4), initializeStrength();
      distances = new Array(m4), initializeDistance();
    }
    function initializeStrength() {
      if (!nodes2) return;
      for (var i3 = 0, n2 = links2.length; i3 < n2; ++i3) {
        strengths[i3] = +strength(links2[i3], i3, links2);
      }
    }
    function initializeDistance() {
      if (!nodes2) return;
      for (var i3 = 0, n2 = links2.length; i3 < n2; ++i3) {
        distances[i3] = +distance(links2[i3], i3, links2);
      }
    }
    force.initialize = function(_nodes, _random) {
      nodes2 = _nodes;
      random = _random;
      initialize();
    };
    force.links = function(_3) {
      return arguments.length ? (links2 = _3, initialize(), force) : links2;
    };
    force.id = function(_3) {
      return arguments.length ? (id2 = _3, force) : id2;
    };
    force.iterations = function(_3) {
      return arguments.length ? (iterations = +_3, force) : iterations;
    };
    force.strength = function(_3) {
      return arguments.length ? (strength = typeof _3 === "function" ? _3 : constant3(+_3), initializeStrength(), force) : strength;
    };
    force.distance = function(_3) {
      return arguments.length ? (distance = typeof _3 === "function" ? _3 : constant3(+_3), initializeDistance(), force) : distance;
    };
    return force;
  }
  var a = 1664525;
  var c = 1013904223;
  var m = 4294967296;
  function lcg() {
    let s4 = 1;
    return () => (s4 = (a * s4 + c) % m) / m;
  }
  function x$1(d3) {
    return d3.x;
  }
  function y$1(d3) {
    return d3.y;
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
      var i3, n2 = nodes2.length, node;
      if (iterations === void 0) iterations = 1;
      for (var k4 = 0; k4 < iterations; ++k4) {
        alpha += (alphaTarget - alpha) * alphaDecay;
        forces.forEach(function(force) {
          force(alpha);
        });
        for (i3 = 0; i3 < n2; ++i3) {
          node = nodes2[i3];
          if (node.fx == null) node.x += node.vx *= velocityDecay;
          else node.x = node.fx, node.vx = 0;
          if (node.fy == null) node.y += node.vy *= velocityDecay;
          else node.y = node.fy, node.vy = 0;
        }
      }
      return simulation3;
    }
    function initializeNodes() {
      for (var i3 = 0, n2 = nodes2.length, node; i3 < n2; ++i3) {
        node = nodes2[i3], node.index = i3;
        if (node.fx != null) node.x = node.fx;
        if (node.fy != null) node.y = node.fy;
        if (isNaN(node.x) || isNaN(node.y)) {
          var radius = initialRadius * Math.sqrt(0.5 + i3), angle = i3 * initialAngle;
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
      nodes: function(_3) {
        return arguments.length ? (nodes2 = _3, initializeNodes(), forces.forEach(initializeForce), simulation3) : nodes2;
      },
      alpha: function(_3) {
        return arguments.length ? (alpha = +_3, simulation3) : alpha;
      },
      alphaMin: function(_3) {
        return arguments.length ? (alphaMin = +_3, simulation3) : alphaMin;
      },
      alphaDecay: function(_3) {
        return arguments.length ? (alphaDecay = +_3, simulation3) : +alphaDecay;
      },
      alphaTarget: function(_3) {
        return arguments.length ? (alphaTarget = +_3, simulation3) : alphaTarget;
      },
      velocityDecay: function(_3) {
        return arguments.length ? (velocityDecay = 1 - _3, simulation3) : 1 - velocityDecay;
      },
      randomSource: function(_3) {
        return arguments.length ? (random = _3, forces.forEach(initializeForce), simulation3) : random;
      },
      force: function(name, _3) {
        return arguments.length > 1 ? (_3 == null ? forces.delete(name) : forces.set(name, initializeForce(_3)), simulation3) : forces.get(name);
      },
      find: function(x4, y5, radius) {
        var i3 = 0, n2 = nodes2.length, dx, dy, d22, node, closest;
        if (radius == null) radius = Infinity;
        else radius *= radius;
        for (i3 = 0; i3 < n2; ++i3) {
          node = nodes2[i3];
          dx = x4 - node.x;
          dy = y5 - node.y;
          d22 = dx * dx + dy * dy;
          if (d22 < radius) closest = node, radius = d22;
        }
        return closest;
      },
      on: function(name, _3) {
        return arguments.length > 1 ? (event.on(name, _3), simulation3) : event.on(name);
      }
    };
  }
  function manyBody() {
    var nodes2, node, random, alpha, strength = constant3(-30), strengths, distanceMin2 = 1, distanceMax2 = Infinity, theta2 = 0.81;
    function force(_3) {
      var i3, n2 = nodes2.length, tree = quadtree(nodes2, x$1, y$1).visitAfter(accumulate);
      for (alpha = _3, i3 = 0; i3 < n2; ++i3) node = nodes2[i3], tree.visit(apply);
    }
    function initialize() {
      if (!nodes2) return;
      var i3, n2 = nodes2.length, node2;
      strengths = new Array(n2);
      for (i3 = 0; i3 < n2; ++i3) node2 = nodes2[i3], strengths[node2.index] = +strength(node2, i3, nodes2);
    }
    function accumulate(quad) {
      var strength2 = 0, q2, c4, weight = 0, x4, y5, i3;
      if (quad.length) {
        for (x4 = y5 = i3 = 0; i3 < 4; ++i3) {
          if ((q2 = quad[i3]) && (c4 = Math.abs(q2.value))) {
            strength2 += q2.value, weight += c4, x4 += c4 * q2.x, y5 += c4 * q2.y;
          }
        }
        quad.x = x4 / weight;
        quad.y = y5 / weight;
      } else {
        q2 = quad;
        q2.x = q2.data.x;
        q2.y = q2.data.y;
        do
          strength2 += strengths[q2.data.index];
        while (q2 = q2.next);
      }
      quad.value = strength2;
    }
    function apply(quad, x1, _3, x22) {
      if (!quad.value) return true;
      var x4 = quad.x - node.x, y5 = quad.y - node.y, w2 = x22 - x1, l3 = x4 * x4 + y5 * y5;
      if (w2 * w2 / theta2 < l3) {
        if (l3 < distanceMax2) {
          if (x4 === 0) x4 = jiggle(random), l3 += x4 * x4;
          if (y5 === 0) y5 = jiggle(random), l3 += y5 * y5;
          if (l3 < distanceMin2) l3 = Math.sqrt(distanceMin2 * l3);
          node.vx += x4 * quad.value * alpha / l3;
          node.vy += y5 * quad.value * alpha / l3;
        }
        return true;
      } else if (quad.length || l3 >= distanceMax2) return;
      if (quad.data !== node || quad.next) {
        if (x4 === 0) x4 = jiggle(random), l3 += x4 * x4;
        if (y5 === 0) y5 = jiggle(random), l3 += y5 * y5;
        if (l3 < distanceMin2) l3 = Math.sqrt(distanceMin2 * l3);
      }
      do
        if (quad.data !== node) {
          w2 = strengths[quad.data.index] * alpha / l3;
          node.vx += x4 * w2;
          node.vy += y5 * w2;
        }
      while (quad = quad.next);
    }
    force.initialize = function(_nodes, _random) {
      nodes2 = _nodes;
      random = _random;
      initialize();
    };
    force.strength = function(_3) {
      return arguments.length ? (strength = typeof _3 === "function" ? _3 : constant3(+_3), initialize(), force) : strength;
    };
    force.distanceMin = function(_3) {
      return arguments.length ? (distanceMin2 = _3 * _3, force) : Math.sqrt(distanceMin2);
    };
    force.distanceMax = function(_3) {
      return arguments.length ? (distanceMax2 = _3 * _3, force) : Math.sqrt(distanceMax2);
    };
    force.theta = function(_3) {
      return arguments.length ? (theta2 = _3 * _3, force) : Math.sqrt(theta2);
    };
    return force;
  }
  function x(x4) {
    var strength = constant3(0.1), nodes2, strengths, xz;
    if (typeof x4 !== "function") x4 = constant3(x4 == null ? 0 : +x4);
    function force(alpha) {
      for (var i3 = 0, n2 = nodes2.length, node; i3 < n2; ++i3) {
        node = nodes2[i3], node.vx += (xz[i3] - node.x) * strengths[i3] * alpha;
      }
    }
    function initialize() {
      if (!nodes2) return;
      var i3, n2 = nodes2.length;
      strengths = new Array(n2);
      xz = new Array(n2);
      for (i3 = 0; i3 < n2; ++i3) {
        strengths[i3] = isNaN(xz[i3] = +x4(nodes2[i3], i3, nodes2)) ? 0 : +strength(nodes2[i3], i3, nodes2);
      }
    }
    force.initialize = function(_3) {
      nodes2 = _3;
      initialize();
    };
    force.strength = function(_3) {
      return arguments.length ? (strength = typeof _3 === "function" ? _3 : constant3(+_3), initialize(), force) : strength;
    };
    force.x = function(_3) {
      return arguments.length ? (x4 = typeof _3 === "function" ? _3 : constant3(+_3), initialize(), force) : x4;
    };
    return force;
  }
  function y(y5) {
    var strength = constant3(0.1), nodes2, strengths, yz;
    if (typeof y5 !== "function") y5 = constant3(y5 == null ? 0 : +y5);
    function force(alpha) {
      for (var i3 = 0, n2 = nodes2.length, node; i3 < n2; ++i3) {
        node = nodes2[i3], node.vy += (yz[i3] - node.y) * strengths[i3] * alpha;
      }
    }
    function initialize() {
      if (!nodes2) return;
      var i3, n2 = nodes2.length;
      strengths = new Array(n2);
      yz = new Array(n2);
      for (i3 = 0; i3 < n2; ++i3) {
        strengths[i3] = isNaN(yz[i3] = +y5(nodes2[i3], i3, nodes2)) ? 0 : +strength(nodes2[i3], i3, nodes2);
      }
    }
    force.initialize = function(_3) {
      nodes2 = _3;
      initialize();
    };
    force.strength = function(_3) {
      return arguments.length ? (strength = typeof _3 === "function" ? _3 : constant3(+_3), initialize(), force) : strength;
    };
    force.y = function(_3) {
      return arguments.length ? (y5 = typeof _3 === "function" ? _3 : constant3(+_3), initialize(), force) : y5;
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
    var m4, l3;
    format2 = (format2 + "").trim().toLowerCase();
    return (m4 = reHex.exec(format2)) ? (l3 = m4[1].length, m4 = parseInt(m4[1], 16), l3 === 6 ? rgbn(m4) : l3 === 3 ? new Rgb(m4 >> 8 & 15 | m4 >> 4 & 240, m4 >> 4 & 15 | m4 & 240, (m4 & 15) << 4 | m4 & 15, 1) : l3 === 8 ? rgba(m4 >> 24 & 255, m4 >> 16 & 255, m4 >> 8 & 255, (m4 & 255) / 255) : l3 === 4 ? rgba(m4 >> 12 & 15 | m4 >> 8 & 240, m4 >> 8 & 15 | m4 >> 4 & 240, m4 >> 4 & 15 | m4 & 240, ((m4 & 15) << 4 | m4 & 15) / 255) : null) : (m4 = reRgbInteger.exec(format2)) ? new Rgb(m4[1], m4[2], m4[3], 1) : (m4 = reRgbPercent.exec(format2)) ? new Rgb(m4[1] * 255 / 100, m4[2] * 255 / 100, m4[3] * 255 / 100, 1) : (m4 = reRgbaInteger.exec(format2)) ? rgba(m4[1], m4[2], m4[3], m4[4]) : (m4 = reRgbaPercent.exec(format2)) ? rgba(m4[1] * 255 / 100, m4[2] * 255 / 100, m4[3] * 255 / 100, m4[4]) : (m4 = reHslPercent.exec(format2)) ? hsla(m4[1], m4[2] / 100, m4[3] / 100, 1) : (m4 = reHslaPercent.exec(format2)) ? hsla(m4[1], m4[2] / 100, m4[3] / 100, m4[4]) : named.hasOwnProperty(format2) ? rgbn(named[format2]) : format2 === "transparent" ? new Rgb(NaN, NaN, NaN, 0) : null;
  }
  function rgbn(n2) {
    return new Rgb(n2 >> 16 & 255, n2 >> 8 & 255, n2 & 255, 1);
  }
  function rgba(r3, g4, b, a6) {
    if (a6 <= 0) r3 = g4 = b = NaN;
    return new Rgb(r3, g4, b, a6);
  }
  function rgbConvert(o4) {
    if (!(o4 instanceof Color)) o4 = color(o4);
    if (!o4) return new Rgb();
    o4 = o4.rgb();
    return new Rgb(o4.r, o4.g, o4.b, o4.opacity);
  }
  function rgb(r3, g4, b, opacity) {
    return arguments.length === 1 ? rgbConvert(r3) : new Rgb(r3, g4, b, opacity == null ? 1 : opacity);
  }
  function Rgb(r3, g4, b, opacity) {
    this.r = +r3;
    this.g = +g4;
    this.b = +b;
    this.opacity = +opacity;
  }
  define(Rgb, rgb, extend(Color, {
    brighter(k4) {
      k4 = k4 == null ? brighter : Math.pow(brighter, k4);
      return new Rgb(this.r * k4, this.g * k4, this.b * k4, this.opacity);
    },
    darker(k4) {
      k4 = k4 == null ? darker : Math.pow(darker, k4);
      return new Rgb(this.r * k4, this.g * k4, this.b * k4, this.opacity);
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
    const a6 = clampa(this.opacity);
    return `${a6 === 1 ? "rgb(" : "rgba("}${clampi(this.r)}, ${clampi(this.g)}, ${clampi(this.b)}${a6 === 1 ? ")" : `, ${a6})`}`;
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
  function hsla(h3, s4, l3, a6) {
    if (a6 <= 0) h3 = s4 = l3 = NaN;
    else if (l3 <= 0 || l3 >= 1) h3 = s4 = NaN;
    else if (s4 <= 0) h3 = NaN;
    return new Hsl(h3, s4, l3, a6);
  }
  function hslConvert(o4) {
    if (o4 instanceof Hsl) return new Hsl(o4.h, o4.s, o4.l, o4.opacity);
    if (!(o4 instanceof Color)) o4 = color(o4);
    if (!o4) return new Hsl();
    if (o4 instanceof Hsl) return o4;
    o4 = o4.rgb();
    var r3 = o4.r / 255, g4 = o4.g / 255, b = o4.b / 255, min = Math.min(r3, g4, b), max = Math.max(r3, g4, b), h3 = NaN, s4 = max - min, l3 = (max + min) / 2;
    if (s4) {
      if (r3 === max) h3 = (g4 - b) / s4 + (g4 < b) * 6;
      else if (g4 === max) h3 = (b - r3) / s4 + 2;
      else h3 = (r3 - g4) / s4 + 4;
      s4 /= l3 < 0.5 ? max + min : 2 - max - min;
      h3 *= 60;
    } else {
      s4 = l3 > 0 && l3 < 1 ? 0 : h3;
    }
    return new Hsl(h3, s4, l3, o4.opacity);
  }
  function hsl(h3, s4, l3, opacity) {
    return arguments.length === 1 ? hslConvert(h3) : new Hsl(h3, s4, l3, opacity == null ? 1 : opacity);
  }
  function Hsl(h3, s4, l3, opacity) {
    this.h = +h3;
    this.s = +s4;
    this.l = +l3;
    this.opacity = +opacity;
  }
  define(Hsl, hsl, extend(Color, {
    brighter(k4) {
      k4 = k4 == null ? brighter : Math.pow(brighter, k4);
      return new Hsl(this.h, this.s, this.l * k4, this.opacity);
    },
    darker(k4) {
      k4 = k4 == null ? darker : Math.pow(darker, k4);
      return new Hsl(this.h, this.s, this.l * k4, this.opacity);
    },
    rgb() {
      var h3 = this.h % 360 + (this.h < 0) * 360, s4 = isNaN(h3) || isNaN(this.s) ? 0 : this.s, l3 = this.l, m22 = l3 + (l3 < 0.5 ? l3 : 1 - l3) * s4, m1 = 2 * l3 - m22;
      return new Rgb(
        hsl2rgb(h3 >= 240 ? h3 - 240 : h3 + 120, m1, m22),
        hsl2rgb(h3, m1, m22),
        hsl2rgb(h3 < 120 ? h3 + 240 : h3 - 120, m1, m22),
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
      const a6 = clampa(this.opacity);
      return `${a6 === 1 ? "hsl(" : "hsla("}${clamph(this.h)}, ${clampt(this.s) * 100}%, ${clampt(this.l) * 100}%${a6 === 1 ? ")" : `, ${a6})`}`;
    }
  }));
  function clamph(value2) {
    value2 = (value2 || 0) % 360;
    return value2 < 0 ? value2 + 360 : value2;
  }
  function clampt(value2) {
    return Math.max(0, Math.min(1, value2 || 0));
  }
  function hsl2rgb(h3, m1, m22) {
    return (h3 < 60 ? m1 + (m22 - m1) * h3 / 60 : h3 < 180 ? m22 : h3 < 240 ? m1 + (m22 - m1) * (240 - h3) / 60 : m1) * 255;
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
  function labConvert(o4) {
    if (o4 instanceof Lab) return new Lab(o4.l, o4.a, o4.b, o4.opacity);
    if (o4 instanceof Hcl) return hcl2lab(o4);
    if (!(o4 instanceof Rgb)) o4 = rgbConvert(o4);
    var r3 = rgb2lrgb(o4.r), g4 = rgb2lrgb(o4.g), b = rgb2lrgb(o4.b), y5 = xyz2lab((0.2225045 * r3 + 0.7168786 * g4 + 0.0606169 * b) / Yn), x4, z3;
    if (r3 === g4 && g4 === b) x4 = z3 = y5;
    else {
      x4 = xyz2lab((0.4360747 * r3 + 0.3850649 * g4 + 0.1430804 * b) / Xn);
      z3 = xyz2lab((0.0139322 * r3 + 0.0971045 * g4 + 0.7141733 * b) / Zn);
    }
    return new Lab(116 * y5 - 16, 500 * (x4 - y5), 200 * (y5 - z3), o4.opacity);
  }
  function lab(l3, a6, b, opacity) {
    return arguments.length === 1 ? labConvert(l3) : new Lab(l3, a6, b, opacity == null ? 1 : opacity);
  }
  function Lab(l3, a6, b, opacity) {
    this.l = +l3;
    this.a = +a6;
    this.b = +b;
    this.opacity = +opacity;
  }
  define(Lab, lab, extend(Color, {
    brighter(k4) {
      return new Lab(this.l + K * (k4 == null ? 1 : k4), this.a, this.b, this.opacity);
    },
    darker(k4) {
      return new Lab(this.l - K * (k4 == null ? 1 : k4), this.a, this.b, this.opacity);
    },
    rgb() {
      var y5 = (this.l + 16) / 116, x4 = isNaN(this.a) ? y5 : y5 + this.a / 500, z3 = isNaN(this.b) ? y5 : y5 - this.b / 200;
      x4 = Xn * lab2xyz(x4);
      y5 = Yn * lab2xyz(y5);
      z3 = Zn * lab2xyz(z3);
      return new Rgb(
        lrgb2rgb(3.1338561 * x4 - 1.6168667 * y5 - 0.4906146 * z3),
        lrgb2rgb(-0.9787684 * x4 + 1.9161415 * y5 + 0.033454 * z3),
        lrgb2rgb(0.0719453 * x4 - 0.2289914 * y5 + 1.4052427 * z3),
        this.opacity
      );
    }
  }));
  function xyz2lab(t5) {
    return t5 > t3 ? Math.pow(t5, 1 / 3) : t5 / t2 + t0;
  }
  function lab2xyz(t5) {
    return t5 > t1 ? t5 * t5 * t5 : t2 * (t5 - t0);
  }
  function lrgb2rgb(x4) {
    return 255 * (x4 <= 31308e-7 ? 12.92 * x4 : 1.055 * Math.pow(x4, 1 / 2.4) - 0.055);
  }
  function rgb2lrgb(x4) {
    return (x4 /= 255) <= 0.04045 ? x4 / 12.92 : Math.pow((x4 + 0.055) / 1.055, 2.4);
  }
  function hclConvert(o4) {
    if (o4 instanceof Hcl) return new Hcl(o4.h, o4.c, o4.l, o4.opacity);
    if (!(o4 instanceof Lab)) o4 = labConvert(o4);
    if (o4.a === 0 && o4.b === 0) return new Hcl(NaN, 0 < o4.l && o4.l < 100 ? 0 : NaN, o4.l, o4.opacity);
    var h3 = Math.atan2(o4.b, o4.a) * degrees;
    return new Hcl(h3 < 0 ? h3 + 360 : h3, Math.sqrt(o4.a * o4.a + o4.b * o4.b), o4.l, o4.opacity);
  }
  function hcl(h3, c4, l3, opacity) {
    return arguments.length === 1 ? hclConvert(h3) : new Hcl(h3, c4, l3, opacity == null ? 1 : opacity);
  }
  function Hcl(h3, c4, l3, opacity) {
    this.h = +h3;
    this.c = +c4;
    this.l = +l3;
    this.opacity = +opacity;
  }
  function hcl2lab(o4) {
    if (isNaN(o4.h)) return new Lab(o4.l, 0, 0, o4.opacity);
    var h3 = o4.h * radians;
    return new Lab(o4.l, Math.cos(h3) * o4.c, Math.sin(h3) * o4.c, o4.opacity);
  }
  define(Hcl, hcl, extend(Color, {
    brighter(k4) {
      return new Hcl(this.h, this.c, this.l + K * (k4 == null ? 1 : k4), this.opacity);
    },
    darker(k4) {
      return new Hcl(this.h, this.c, this.l - K * (k4 == null ? 1 : k4), this.opacity);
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
  function cubehelixConvert(o4) {
    if (o4 instanceof Cubehelix) return new Cubehelix(o4.h, o4.s, o4.l, o4.opacity);
    if (!(o4 instanceof Rgb)) o4 = rgbConvert(o4);
    var r3 = o4.r / 255, g4 = o4.g / 255, b = o4.b / 255, l3 = (BC_DA * b + ED * r3 - EB * g4) / (BC_DA + ED - EB), bl = b - l3, k4 = (E * (g4 - l3) - C * bl) / D, s4 = Math.sqrt(k4 * k4 + bl * bl) / (E * l3 * (1 - l3)), h3 = s4 ? Math.atan2(k4, bl) * degrees - 120 : NaN;
    return new Cubehelix(h3 < 0 ? h3 + 360 : h3, s4, l3, o4.opacity);
  }
  function cubehelix(h3, s4, l3, opacity) {
    return arguments.length === 1 ? cubehelixConvert(h3) : new Cubehelix(h3, s4, l3, opacity == null ? 1 : opacity);
  }
  function Cubehelix(h3, s4, l3, opacity) {
    this.h = +h3;
    this.s = +s4;
    this.l = +l3;
    this.opacity = +opacity;
  }
  define(Cubehelix, cubehelix, extend(Color, {
    brighter(k4) {
      k4 = k4 == null ? brighter : Math.pow(brighter, k4);
      return new Cubehelix(this.h, this.s, this.l * k4, this.opacity);
    },
    darker(k4) {
      k4 = k4 == null ? darker : Math.pow(darker, k4);
      return new Cubehelix(this.h, this.s, this.l * k4, this.opacity);
    },
    rgb() {
      var h3 = isNaN(this.h) ? 0 : (this.h + 120) * radians, l3 = +this.l, a6 = isNaN(this.s) ? 0 : this.s * l3 * (1 - l3), cosh2 = Math.cos(h3), sinh2 = Math.sin(h3);
      return new Rgb(
        255 * (l3 + a6 * (A * cosh2 + B * sinh2)),
        255 * (l3 + a6 * (C * cosh2 + D * sinh2)),
        255 * (l3 + a6 * (E * cosh2)),
        this.opacity
      );
    }
  }));

  // node_modules/.pnpm/d3-interpolate@3.0.2/node_modules/d3-interpolate/dist/d3-interpolate.mjs
  function basis(t12, v0, v1, v22, v3) {
    var t22 = t12 * t12, t32 = t22 * t12;
    return ((1 - 3 * t12 + 3 * t22 - t32) * v0 + (4 - 6 * t22 + 3 * t32) * v1 + (1 + 3 * t12 + 3 * t22 - 3 * t32) * v22 + t32 * v3) / 6;
  }
  function basis$1(values) {
    var n2 = values.length - 1;
    return function(t5) {
      var i3 = t5 <= 0 ? t5 = 0 : t5 >= 1 ? (t5 = 1, n2 - 1) : Math.floor(t5 * n2), v1 = values[i3], v22 = values[i3 + 1], v0 = i3 > 0 ? values[i3 - 1] : 2 * v1 - v22, v3 = i3 < n2 - 1 ? values[i3 + 2] : 2 * v22 - v1;
      return basis((t5 - i3 / n2) * n2, v0, v1, v22, v3);
    };
  }
  function basisClosed(values) {
    var n2 = values.length;
    return function(t5) {
      var i3 = Math.floor(((t5 %= 1) < 0 ? ++t5 : t5) * n2), v0 = values[(i3 + n2 - 1) % n2], v1 = values[i3 % n2], v22 = values[(i3 + 1) % n2], v3 = values[(i3 + 2) % n2];
      return basis((t5 - i3 / n2) * n2, v0, v1, v22, v3);
    };
  }
  var constant4 = (x4) => () => x4;
  function linear(a6, d3) {
    return function(t5) {
      return a6 + t5 * d3;
    };
  }
  function exponential(a6, b, y5) {
    return a6 = Math.pow(a6, y5), b = Math.pow(b, y5) - a6, y5 = 1 / y5, function(t5) {
      return Math.pow(a6 + t5 * b, y5);
    };
  }
  function hue$1(a6, b) {
    var d3 = b - a6;
    return d3 ? linear(a6, d3 > 180 || d3 < -180 ? d3 - 360 * Math.round(d3 / 360) : d3) : constant4(isNaN(a6) ? b : a6);
  }
  function gamma(y5) {
    return (y5 = +y5) === 1 ? nogamma : function(a6, b) {
      return b - a6 ? exponential(a6, b, y5) : constant4(isNaN(a6) ? b : a6);
    };
  }
  function nogamma(a6, b) {
    var d3 = b - a6;
    return d3 ? linear(a6, d3) : constant4(isNaN(a6) ? b : a6);
  }
  var rgb2 = (function rgbGamma(y5) {
    var color2 = gamma(y5);
    function rgb3(start2, end) {
      var r3 = color2((start2 = rgb(start2)).r, (end = rgb(end)).r), g4 = color2(start2.g, end.g), b = color2(start2.b, end.b), opacity = nogamma(start2.opacity, end.opacity);
      return function(t5) {
        start2.r = r3(t5);
        start2.g = g4(t5);
        start2.b = b(t5);
        start2.opacity = opacity(t5);
        return start2 + "";
      };
    }
    rgb3.gamma = rgbGamma;
    return rgb3;
  })(1);
  function rgbSpline(spline) {
    return function(colors) {
      var n2 = colors.length, r3 = new Array(n2), g4 = new Array(n2), b = new Array(n2), i3, color2;
      for (i3 = 0; i3 < n2; ++i3) {
        color2 = rgb(colors[i3]);
        r3[i3] = color2.r || 0;
        g4[i3] = color2.g || 0;
        b[i3] = color2.b || 0;
      }
      r3 = spline(r3);
      g4 = spline(g4);
      b = spline(b);
      color2.opacity = 1;
      return function(t5) {
        color2.r = r3(t5);
        color2.g = g4(t5);
        color2.b = b(t5);
        return color2 + "";
      };
    };
  }
  var rgbBasis = rgbSpline(basis$1);
  var rgbBasisClosed = rgbSpline(basisClosed);
  function numberArray(a6, b) {
    if (!b) b = [];
    var n2 = a6 ? Math.min(b.length, a6.length) : 0, c4 = b.slice(), i3;
    return function(t5) {
      for (i3 = 0; i3 < n2; ++i3) c4[i3] = a6[i3] * (1 - t5) + b[i3] * t5;
      return c4;
    };
  }
  function isNumberArray(x4) {
    return ArrayBuffer.isView(x4) && !(x4 instanceof DataView);
  }
  function genericArray(a6, b) {
    var nb = b ? b.length : 0, na = a6 ? Math.min(nb, a6.length) : 0, x4 = new Array(na), c4 = new Array(nb), i3;
    for (i3 = 0; i3 < na; ++i3) x4[i3] = value(a6[i3], b[i3]);
    for (; i3 < nb; ++i3) c4[i3] = b[i3];
    return function(t5) {
      for (i3 = 0; i3 < na; ++i3) c4[i3] = x4[i3](t5);
      return c4;
    };
  }
  function date(a6, b) {
    var d3 = /* @__PURE__ */ new Date();
    return a6 = +a6, b = +b, function(t5) {
      return d3.setTime(a6 * (1 - t5) + b * t5), d3;
    };
  }
  function number(a6, b) {
    return a6 = +a6, b = +b, function(t5) {
      return a6 * (1 - t5) + b * t5;
    };
  }
  function object(a6, b) {
    var i3 = {}, c4 = {}, k4;
    if (a6 === null || typeof a6 !== "object") a6 = {};
    if (b === null || typeof b !== "object") b = {};
    for (k4 in b) {
      if (k4 in a6) {
        i3[k4] = value(a6[k4], b[k4]);
      } else {
        c4[k4] = b[k4];
      }
    }
    return function(t5) {
      for (k4 in i3) c4[k4] = i3[k4](t5);
      return c4;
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
    return function(t5) {
      return b(t5) + "";
    };
  }
  function string(a6, b) {
    var bi = reA.lastIndex = reB.lastIndex = 0, am, bm, bs, i3 = -1, s4 = [], q2 = [];
    a6 = a6 + "", b = b + "";
    while ((am = reA.exec(a6)) && (bm = reB.exec(b))) {
      if ((bs = bm.index) > bi) {
        bs = b.slice(bi, bs);
        if (s4[i3]) s4[i3] += bs;
        else s4[++i3] = bs;
      }
      if ((am = am[0]) === (bm = bm[0])) {
        if (s4[i3]) s4[i3] += bm;
        else s4[++i3] = bm;
      } else {
        s4[++i3] = null;
        q2.push({ i: i3, x: number(am, bm) });
      }
      bi = reB.lastIndex;
    }
    if (bi < b.length) {
      bs = b.slice(bi);
      if (s4[i3]) s4[i3] += bs;
      else s4[++i3] = bs;
    }
    return s4.length < 2 ? q2[0] ? one(q2[0].x) : zero(b) : (b = q2.length, function(t5) {
      for (var i4 = 0, o4; i4 < b; ++i4) s4[(o4 = q2[i4]).i] = o4.x(t5);
      return s4.join("");
    });
  }
  function value(a6, b) {
    var t5 = typeof b, c4;
    return b == null || t5 === "boolean" ? constant4(b) : (t5 === "number" ? number : t5 === "string" ? (c4 = color(b)) ? (b = c4, rgb2) : string : b instanceof color ? rgb2 : b instanceof Date ? date : isNumberArray(b) ? numberArray : Array.isArray(b) ? genericArray : typeof b.valueOf !== "function" && typeof b.toString !== "function" || isNaN(b) ? object : number)(a6, b);
  }
  function round(a6, b) {
    return a6 = +a6, b = +b, function(t5) {
      return Math.round(a6 * (1 - t5) + b * t5);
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
  function decompose(a6, b, c4, d3, e3, f4) {
    var scaleX, scaleY, skewX;
    if (scaleX = Math.sqrt(a6 * a6 + b * b)) a6 /= scaleX, b /= scaleX;
    if (skewX = a6 * c4 + b * d3) c4 -= a6 * skewX, d3 -= b * skewX;
    if (scaleY = Math.sqrt(c4 * c4 + d3 * d3)) c4 /= scaleY, d3 /= scaleY, skewX /= scaleY;
    if (a6 * d3 < b * c4) a6 = -a6, b = -b, skewX = -skewX, scaleX = -scaleX;
    return {
      translateX: e3,
      translateY: f4,
      rotate: Math.atan2(b, a6) * degrees2,
      skewX: Math.atan(skewX) * degrees2,
      scaleX,
      scaleY
    };
  }
  var svgNode;
  function parseCss(value2) {
    const m4 = new (typeof DOMMatrix === "function" ? DOMMatrix : WebKitCSSMatrix)(value2 + "");
    return m4.isIdentity ? identity : decompose(m4.a, m4.b, m4.c, m4.d, m4.e, m4.f);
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
    function pop(s4) {
      return s4.length ? s4.pop() + " " : "";
    }
    function translate(xa, ya, xb, yb, s4, q2) {
      if (xa !== xb || ya !== yb) {
        var i3 = s4.push("translate(", null, pxComma, null, pxParen);
        q2.push({ i: i3 - 4, x: number(xa, xb) }, { i: i3 - 2, x: number(ya, yb) });
      } else if (xb || yb) {
        s4.push("translate(" + xb + pxComma + yb + pxParen);
      }
    }
    function rotate(a6, b, s4, q2) {
      if (a6 !== b) {
        if (a6 - b > 180) b += 360;
        else if (b - a6 > 180) a6 += 360;
        q2.push({ i: s4.push(pop(s4) + "rotate(", null, degParen) - 2, x: number(a6, b) });
      } else if (b) {
        s4.push(pop(s4) + "rotate(" + b + degParen);
      }
    }
    function skewX(a6, b, s4, q2) {
      if (a6 !== b) {
        q2.push({ i: s4.push(pop(s4) + "skewX(", null, degParen) - 2, x: number(a6, b) });
      } else if (b) {
        s4.push(pop(s4) + "skewX(" + b + degParen);
      }
    }
    function scale(xa, ya, xb, yb, s4, q2) {
      if (xa !== xb || ya !== yb) {
        var i3 = s4.push(pop(s4) + "scale(", null, ",", null, ")");
        q2.push({ i: i3 - 4, x: number(xa, xb) }, { i: i3 - 2, x: number(ya, yb) });
      } else if (xb !== 1 || yb !== 1) {
        s4.push(pop(s4) + "scale(" + xb + "," + yb + ")");
      }
    }
    return function(a6, b) {
      var s4 = [], q2 = [];
      a6 = parse(a6), b = parse(b);
      translate(a6.translateX, a6.translateY, b.translateX, b.translateY, s4, q2);
      rotate(a6.rotate, b.rotate, s4, q2);
      skewX(a6.skewX, b.skewX, s4, q2);
      scale(a6.scaleX, a6.scaleY, b.scaleX, b.scaleY, s4, q2);
      a6 = b = null;
      return function(t5) {
        var i3 = -1, n2 = q2.length, o4;
        while (++i3 < n2) s4[(o4 = q2[i3]).i] = o4.x(t5);
        return s4.join("");
      };
    };
  }
  var interpolateTransformCss = interpolateTransform(parseCss, "px, ", "px)", "deg)");
  var interpolateTransformSvg = interpolateTransform(parseSvg, ", ", ")", ")");
  var epsilon2 = 1e-12;
  function cosh(x4) {
    return ((x4 = Math.exp(x4)) + 1 / x4) / 2;
  }
  function sinh(x4) {
    return ((x4 = Math.exp(x4)) - 1 / x4) / 2;
  }
  function tanh(x4) {
    return ((x4 = Math.exp(2 * x4)) - 1) / (x4 + 1);
  }
  var zoom = (function zoomRho(rho, rho2, rho4) {
    function zoom4(p0, p1) {
      var ux0 = p0[0], uy0 = p0[1], w0 = p0[2], ux1 = p1[0], uy1 = p1[1], w1 = p1[2], dx = ux1 - ux0, dy = uy1 - uy0, d22 = dx * dx + dy * dy, i3, S2;
      if (d22 < epsilon2) {
        S2 = Math.log(w1 / w0) / rho;
        i3 = function(t5) {
          return [
            ux0 + t5 * dx,
            uy0 + t5 * dy,
            w0 * Math.exp(rho * t5 * S2)
          ];
        };
      } else {
        var d1 = Math.sqrt(d22), b02 = (w1 * w1 - w0 * w0 + rho4 * d22) / (2 * w0 * rho2 * d1), b12 = (w1 * w1 - w0 * w0 - rho4 * d22) / (2 * w1 * rho2 * d1), r0 = Math.log(Math.sqrt(b02 * b02 + 1) - b02), r1 = Math.log(Math.sqrt(b12 * b12 + 1) - b12);
        S2 = (r1 - r0) / rho;
        i3 = function(t5) {
          var s4 = t5 * S2, coshr0 = cosh(r0), u3 = w0 / (rho2 * d1) * (coshr0 * tanh(rho * s4 + r0) - sinh(r0));
          return [
            ux0 + u3 * dx,
            uy0 + u3 * dy,
            w0 * coshr0 / cosh(rho * s4 + r0)
          ];
        };
      }
      i3.duration = Math.abs(S2) * 1e3 * rho / Math.SQRT2;
      return i3;
    }
    zoom4.rho = function(_3) {
      var _1 = Math.max(1e-3, +_3), _22 = _1 * _1, _4 = _22 * _22;
      return zoomRho(_1, _22, _4);
    };
    return zoom4;
  })(Math.SQRT2, 2, 4);
  function hsl2(hue) {
    return function(start2, end) {
      var h3 = hue((start2 = hsl(start2)).h, (end = hsl(end)).h), s4 = nogamma(start2.s, end.s), l3 = nogamma(start2.l, end.l), opacity = nogamma(start2.opacity, end.opacity);
      return function(t5) {
        start2.h = h3(t5);
        start2.s = s4(t5);
        start2.l = l3(t5);
        start2.opacity = opacity(t5);
        return start2 + "";
      };
    };
  }
  var hsl_default = hsl2(hue$1);
  var hslLong = hsl2(nogamma);
  function hcl2(hue) {
    return function(start2, end) {
      var h3 = hue((start2 = hcl(start2)).h, (end = hcl(end)).h), c4 = nogamma(start2.c, end.c), l3 = nogamma(start2.l, end.l), opacity = nogamma(start2.opacity, end.opacity);
      return function(t5) {
        start2.h = h3(t5);
        start2.c = c4(t5);
        start2.l = l3(t5);
        start2.opacity = opacity(t5);
        return start2 + "";
      };
    };
  }
  var hcl_default = hcl2(hue$1);
  var hclLong = hcl2(nogamma);
  function cubehelix2(hue) {
    return (function cubehelixGamma(y5) {
      y5 = +y5;
      function cubehelix3(start2, end) {
        var h3 = hue((start2 = cubehelix(start2)).h, (end = cubehelix(end)).h), s4 = nogamma(start2.s, end.s), l3 = nogamma(start2.l, end.l), opacity = nogamma(start2.opacity, end.opacity);
        return function(t5) {
          start2.h = h3(t5);
          start2.s = s4(t5);
          start2.l = l3(Math.pow(t5, y5));
          start2.opacity = opacity(t5);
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
      var i3, j2, n2, o4;
      if (self.state !== SCHEDULED) return stop();
      for (i3 in schedules) {
        o4 = schedules[i3];
        if (o4.name !== self.name) continue;
        if (o4.state === STARTED) return timeout(start2);
        if (o4.state === RUNNING) {
          o4.state = ENDED;
          o4.timer.stop();
          o4.on.call("interrupt", node, node.__data__, o4.index, o4.group);
          delete schedules[i3];
        } else if (+i3 < id2) {
          o4.state = ENDED;
          o4.timer.stop();
          o4.on.call("cancel", node, node.__data__, o4.index, o4.group);
          delete schedules[i3];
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
      tween = new Array(n2 = self.tween.length);
      for (i3 = 0, j2 = -1; i3 < n2; ++i3) {
        if (o4 = self.tween[i3].value.call(node, node.__data__, self.index, self.group)) {
          tween[++j2] = o4;
        }
      }
      tween.length = j2 + 1;
    }
    function tick(elapsed) {
      var t5 = elapsed < self.duration ? self.ease.call(null, elapsed / self.duration) : (self.timer.restart(stop), self.state = ENDING, 1), i3 = -1, n2 = tween.length;
      while (++i3 < n2) {
        tween[i3].call(node, t5);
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
      for (var i3 in schedules) return;
      delete node.__transition;
    }
  }
  function interrupt(node, name) {
    var schedules = node.__transition, schedule2, active, empty2 = true, i3;
    if (!schedules) return;
    name = name == null ? null : name + "";
    for (i3 in schedules) {
      if ((schedule2 = schedules[i3]).name !== name) {
        empty2 = false;
        continue;
      }
      active = schedule2.state > STARTING && schedule2.state < ENDING;
      schedule2.state = ENDED;
      schedule2.timer.stop();
      schedule2.on.call(active ? "interrupt" : "cancel", node, node.__data__, schedule2.index, schedule2.group);
      delete schedules[i3];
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
        for (var i3 = 0, n2 = tween1.length; i3 < n2; ++i3) {
          if (tween1[i3].name === name) {
            tween1 = tween1.slice();
            tween1.splice(i3, 1);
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
        for (var t5 = { name, value: value2 }, i3 = 0, n2 = tween1.length; i3 < n2; ++i3) {
          if (tween1[i3].name === name) {
            tween1[i3] = t5;
            break;
          }
        }
        if (i3 === n2) tween1.push(t5);
      }
      schedule2.tween = tween1;
    };
  }
  function transition_tween(name, value2) {
    var id2 = this._id;
    name += "";
    if (arguments.length < 2) {
      var tween = get2(this.node(), id2).tween;
      for (var i3 = 0, n2 = tween.length, t5; i3 < n2; ++i3) {
        if ((t5 = tween[i3]).name === name) {
          return t5.value;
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
  function interpolate(a6, b) {
    var c4;
    return (typeof b === "number" ? number : b instanceof color ? rgb2 : (c4 = color(b)) ? (b = c4, rgb2) : string)(a6, b);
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
    var fullname = namespace(name), i3 = fullname === "transform" ? interpolateTransformSvg : interpolate;
    return this.attrTween(name, typeof value2 === "function" ? (fullname.local ? attrFunctionNS2 : attrFunction2)(fullname, i3, tweenValue(this, "attr." + name, value2)) : value2 == null ? (fullname.local ? attrRemoveNS2 : attrRemove2)(fullname) : (fullname.local ? attrConstantNS2 : attrConstant2)(fullname, i3, value2));
  }
  function attrInterpolate(name, i3) {
    return function(t5) {
      this.setAttribute(name, i3.call(this, t5));
    };
  }
  function attrInterpolateNS(fullname, i3) {
    return function(t5) {
      this.setAttributeNS(fullname.space, fullname.local, i3.call(this, t5));
    };
  }
  function attrTweenNS(fullname, value2) {
    var t02, i0;
    function tween() {
      var i3 = value2.apply(this, arguments);
      if (i3 !== i0) t02 = (i0 = i3) && attrInterpolateNS(fullname, i3);
      return t02;
    }
    tween._value = value2;
    return tween;
  }
  function attrTween(name, value2) {
    var t02, i0;
    function tween() {
      var i3 = value2.apply(this, arguments);
      if (i3 !== i0) t02 = (i0 = i3) && attrInterpolate(name, i3);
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
      var v3 = value2.apply(this, arguments);
      if (typeof v3 !== "function") throw new Error();
      set2(this, id2).ease = v3;
    };
  }
  function transition_easeVarying(value2) {
    if (typeof value2 !== "function") throw new Error();
    return this.each(easeVarying(this._id, value2));
  }
  function transition_filter(match) {
    if (typeof match !== "function") match = matcher(match);
    for (var groups = this._groups, m4 = groups.length, subgroups = new Array(m4), j2 = 0; j2 < m4; ++j2) {
      for (var group = groups[j2], n2 = group.length, subgroup = subgroups[j2] = [], node, i3 = 0; i3 < n2; ++i3) {
        if ((node = group[i3]) && match.call(node, node.__data__, i3, group)) {
          subgroup.push(node);
        }
      }
    }
    return new Transition(subgroups, this._parents, this._name, this._id);
  }
  function transition_merge(transition2) {
    if (transition2._id !== this._id) throw new Error();
    for (var groups0 = this._groups, groups1 = transition2._groups, m0 = groups0.length, m1 = groups1.length, m4 = Math.min(m0, m1), merges = new Array(m0), j2 = 0; j2 < m4; ++j2) {
      for (var group0 = groups0[j2], group1 = groups1[j2], n2 = group0.length, merge = merges[j2] = new Array(n2), node, i3 = 0; i3 < n2; ++i3) {
        if (node = group0[i3] || group1[i3]) {
          merge[i3] = node;
        }
      }
    }
    for (; j2 < m0; ++j2) {
      merges[j2] = groups0[j2];
    }
    return new Transition(merges, this._parents, this._name, this._id);
  }
  function start(name) {
    return (name + "").trim().split(/^|\s+/).every(function(t5) {
      var i3 = t5.indexOf(".");
      if (i3 >= 0) t5 = t5.slice(0, i3);
      return !t5 || t5 === "start";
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
      for (var i3 in this.__transition) if (+i3 !== id2) return;
      if (parent) parent.removeChild(this);
    };
  }
  function transition_remove() {
    return this.on("end.remove", removeFunction(this._id));
  }
  function transition_select(select2) {
    var name = this._name, id2 = this._id;
    if (typeof select2 !== "function") select2 = selector(select2);
    for (var groups = this._groups, m4 = groups.length, subgroups = new Array(m4), j2 = 0; j2 < m4; ++j2) {
      for (var group = groups[j2], n2 = group.length, subgroup = subgroups[j2] = new Array(n2), node, subnode, i3 = 0; i3 < n2; ++i3) {
        if ((node = group[i3]) && (subnode = select2.call(node, node.__data__, i3, group))) {
          if ("__data__" in node) subnode.__data__ = node.__data__;
          subgroup[i3] = subnode;
          schedule(subgroup[i3], name, id2, i3, subgroup, get2(node, id2));
        }
      }
    }
    return new Transition(subgroups, this._parents, name, id2);
  }
  function transition_selectAll(select2) {
    var name = this._name, id2 = this._id;
    if (typeof select2 !== "function") select2 = selectorAll(select2);
    for (var groups = this._groups, m4 = groups.length, subgroups = [], parents = [], j2 = 0; j2 < m4; ++j2) {
      for (var group = groups[j2], n2 = group.length, node, i3 = 0; i3 < n2; ++i3) {
        if (node = group[i3]) {
          for (var children2 = select2.call(node, node.__data__, i3, group), child, inherit2 = get2(node, id2), k4 = 0, l3 = children2.length; k4 < l3; ++k4) {
            if (child = children2[k4]) {
              schedule(child, name, id2, k4, children2, inherit2);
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
    var i3 = (name += "") === "transform" ? interpolateTransformCss : interpolate;
    return value2 == null ? this.styleTween(name, styleNull(name, i3)).on("end.style." + name, styleRemove2(name)) : typeof value2 === "function" ? this.styleTween(name, styleFunction2(name, i3, tweenValue(this, "style." + name, value2))).each(styleMaybeRemove(this._id, name)) : this.styleTween(name, styleConstant2(name, i3, value2), priority).on("end.style." + name, null);
  }
  function styleInterpolate(name, i3, priority) {
    return function(t5) {
      this.style.setProperty(name, i3.call(this, t5), priority);
    };
  }
  function styleTween(name, value2, priority) {
    var t5, i0;
    function tween() {
      var i3 = value2.apply(this, arguments);
      if (i3 !== i0) t5 = (i0 = i3) && styleInterpolate(name, i3, priority);
      return t5;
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
  function textInterpolate(i3) {
    return function(t5) {
      this.textContent = i3.call(this, t5);
    };
  }
  function textTween(value2) {
    var t02, i0;
    function tween() {
      var i3 = value2.apply(this, arguments);
      if (i3 !== i0) t02 = (i0 = i3) && textInterpolate(i3);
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
    for (var groups = this._groups, m4 = groups.length, j2 = 0; j2 < m4; ++j2) {
      for (var group = groups[j2], n2 = group.length, node, i3 = 0; i3 < n2; ++i3) {
        if (node = group[i3]) {
          var inherit2 = get2(node, id0);
          schedule(node, name, id1, i3, group, {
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
    for (var groups = this._groups, m4 = groups.length, j2 = 0; j2 < m4; ++j2) {
      for (var group = groups[j2], n2 = group.length, node, i3 = 0; i3 < n2; ++i3) {
        if (node = group[i3]) {
          schedule(node, name, id2, i3, group, timing || inherit(node, id2));
        }
      }
    }
    return new Transition(groups, this._parents, name, id2);
  }
  selection.prototype.interrupt = selection_interrupt;
  selection.prototype.transition = selection_transition;

  // node_modules/.pnpm/d3-zoom@3.0.1/node_modules/d3-zoom/dist/d3-zoom.mjs
  var constant5 = (x4) => () => x4;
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
  function Transform(k4, x4, y5) {
    this.k = k4;
    this.x = x4;
    this.y = y5;
  }
  Transform.prototype = {
    constructor: Transform,
    scale: function(k4) {
      return k4 === 1 ? this : new Transform(this.k * k4, this.x, this.y);
    },
    translate: function(x4, y5) {
      return x4 === 0 & y5 === 0 ? this : new Transform(this.k, this.x + this.k * x4, this.y + this.k * y5);
    },
    apply: function(point2) {
      return [point2[0] * this.k + this.x, point2[1] * this.k + this.y];
    },
    applyX: function(x4) {
      return x4 * this.k + this.x;
    },
    applyY: function(y5) {
      return y5 * this.k + this.y;
    },
    invert: function(location2) {
      return [(location2[0] - this.x) / this.k, (location2[1] - this.y) / this.k];
    },
    invertX: function(x4) {
      return (x4 - this.x) / this.k;
    },
    invertY: function(y5) {
      return (y5 - this.y) / this.k;
    },
    rescaleX: function(x4) {
      return x4.copy().domain(x4.range().map(this.invertX, this).map(x4.invert, x4));
    },
    rescaleY: function(y5) {
      return y5.copy().domain(y5.range().map(this.invertY, this).map(y5.invert, y5));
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
    var e3 = this;
    if (e3 instanceof SVGElement) {
      e3 = e3.ownerSVGElement || e3;
      if (e3.hasAttribute("viewBox")) {
        e3 = e3.viewBox.baseVal;
        return [[e3.x, e3.y], [e3.x + e3.width, e3.y + e3.height]];
      }
      return [[0, 0], [e3.width.baseVal.value, e3.height.baseVal.value]];
    }
    return [[0, 0], [e3.clientWidth, e3.clientHeight]];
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
    zoom4.scaleBy = function(selection2, k4, p3, event) {
      zoom4.scaleTo(selection2, function() {
        var k0 = this.__zoom.k, k1 = typeof k4 === "function" ? k4.apply(this, arguments) : k4;
        return k0 * k1;
      }, p3, event);
    };
    zoom4.scaleTo = function(selection2, k4, p3, event) {
      zoom4.transform(selection2, function() {
        var e3 = extent.apply(this, arguments), t02 = this.__zoom, p0 = p3 == null ? centroid(e3) : typeof p3 === "function" ? p3.apply(this, arguments) : p3, p1 = t02.invert(p0), k1 = typeof k4 === "function" ? k4.apply(this, arguments) : k4;
        return constrain(translate(scale(t02, k1), p0, p1), e3, translateExtent);
      }, p3, event);
    };
    zoom4.translateBy = function(selection2, x4, y5, event) {
      zoom4.transform(selection2, function() {
        return constrain(this.__zoom.translate(
          typeof x4 === "function" ? x4.apply(this, arguments) : x4,
          typeof y5 === "function" ? y5.apply(this, arguments) : y5
        ), extent.apply(this, arguments), translateExtent);
      }, null, event);
    };
    zoom4.translateTo = function(selection2, x4, y5, p3, event) {
      zoom4.transform(selection2, function() {
        var e3 = extent.apply(this, arguments), t5 = this.__zoom, p0 = p3 == null ? centroid(e3) : typeof p3 === "function" ? p3.apply(this, arguments) : p3;
        return constrain(identity2.translate(p0[0], p0[1]).scale(t5.k).translate(
          typeof x4 === "function" ? -x4.apply(this, arguments) : -x4,
          typeof y5 === "function" ? -y5.apply(this, arguments) : -y5
        ), e3, translateExtent);
      }, p3, event);
    };
    function scale(transform2, k4) {
      k4 = Math.max(scaleExtent[0], Math.min(scaleExtent[1], k4));
      return k4 === transform2.k ? transform2 : new Transform(k4, transform2.x, transform2.y);
    }
    function translate(transform2, p0, p1) {
      var x4 = p0[0] - p1[0] * transform2.k, y5 = p0[1] - p1[1] * transform2.k;
      return x4 === transform2.x && y5 === transform2.y ? transform2 : new Transform(transform2.k, x4, y5);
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
        var that = this, args = arguments, g4 = gesture(that, args).event(event), e3 = extent.apply(that, args), p3 = point2 == null ? centroid(e3) : typeof point2 === "function" ? point2.apply(that, args) : point2, w2 = Math.max(e3[1][0] - e3[0][0], e3[1][1] - e3[0][1]), a6 = that.__zoom, b = typeof transform2 === "function" ? transform2.apply(that, args) : transform2, i3 = interpolate2(a6.invert(p3).concat(w2 / a6.k), b.invert(p3).concat(w2 / b.k));
        return function(t5) {
          if (t5 === 1) t5 = b;
          else {
            var l3 = i3(t5), k4 = w2 / l3[2];
            t5 = new Transform(k4, p3[0] - l3[0] * k4, p3[1] - l3[1] * k4);
          }
          g4.zoom(null, t5);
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
        var d3 = select(this.that).datum();
        listeners.call(
          type,
          this.that,
          new ZoomEvent(type, {
            sourceEvent: this.sourceEvent,
            target: zoom4,
            transform: this.that.__zoom,
            dispatch: listeners
          }),
          d3
        );
      }
    };
    function wheeled(event, ...args) {
      if (!filter2.apply(this, arguments)) return;
      var g4 = gesture(this, args).event(event), t5 = this.__zoom, k4 = Math.max(scaleExtent[0], Math.min(scaleExtent[1], t5.k * Math.pow(2, wheelDelta.apply(this, arguments)))), p3 = pointer(event);
      if (g4.wheel) {
        if (g4.mouse[0][0] !== p3[0] || g4.mouse[0][1] !== p3[1]) {
          g4.mouse[1] = t5.invert(g4.mouse[0] = p3);
        }
        clearTimeout(g4.wheel);
      } else if (t5.k === k4) return;
      else {
        g4.mouse = [p3, t5.invert(p3)];
        interrupt(this);
        g4.start();
      }
      noevent2(event);
      g4.wheel = setTimeout(wheelidled, wheelDelay);
      g4.zoom("mouse", constrain(translate(scale(t5, k4), g4.mouse[0], g4.mouse[1]), g4.extent, translateExtent));
      function wheelidled() {
        g4.wheel = null;
        g4.end();
      }
    }
    function mousedowned(event, ...args) {
      if (touchending || !filter2.apply(this, arguments)) return;
      var currentTarget = event.currentTarget, g4 = gesture(this, args, true).event(event), v3 = select(event.view).on("mousemove.zoom", mousemoved, true).on("mouseup.zoom", mouseupped, true), p3 = pointer(event, currentTarget), x0 = event.clientX, y0 = event.clientY;
      nodrag(event.view);
      nopropagation2(event);
      g4.mouse = [p3, this.__zoom.invert(p3)];
      interrupt(this);
      g4.start();
      function mousemoved(event2) {
        noevent2(event2);
        if (!g4.moved) {
          var dx = event2.clientX - x0, dy = event2.clientY - y0;
          g4.moved = dx * dx + dy * dy > clickDistance2;
        }
        g4.event(event2).zoom("mouse", constrain(translate(g4.that.__zoom, g4.mouse[0] = pointer(event2, currentTarget), g4.mouse[1]), g4.extent, translateExtent));
      }
      function mouseupped(event2) {
        v3.on("mousemove.zoom mouseup.zoom", null);
        yesdrag(event2.view, g4.moved);
        noevent2(event2);
        g4.event(event2).end();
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
      var touches = event.touches, n2 = touches.length, g4 = gesture(this, args, event.changedTouches.length === n2).event(event), started, i3, t5, p3;
      nopropagation2(event);
      for (i3 = 0; i3 < n2; ++i3) {
        t5 = touches[i3], p3 = pointer(t5, this);
        p3 = [p3, this.__zoom.invert(p3), t5.identifier];
        if (!g4.touch0) g4.touch0 = p3, started = true, g4.taps = 1 + !!touchstarting;
        else if (!g4.touch1 && g4.touch0[2] !== p3[2]) g4.touch1 = p3, g4.taps = 0;
      }
      if (touchstarting) touchstarting = clearTimeout(touchstarting);
      if (started) {
        if (g4.taps < 2) touchfirst = p3[0], touchstarting = setTimeout(function() {
          touchstarting = null;
        }, touchDelay);
        interrupt(this);
        g4.start();
      }
    }
    function touchmoved(event, ...args) {
      if (!this.__zooming) return;
      var g4 = gesture(this, args).event(event), touches = event.changedTouches, n2 = touches.length, i3, t5, p3, l3;
      noevent2(event);
      for (i3 = 0; i3 < n2; ++i3) {
        t5 = touches[i3], p3 = pointer(t5, this);
        if (g4.touch0 && g4.touch0[2] === t5.identifier) g4.touch0[0] = p3;
        else if (g4.touch1 && g4.touch1[2] === t5.identifier) g4.touch1[0] = p3;
      }
      t5 = g4.that.__zoom;
      if (g4.touch1) {
        var p0 = g4.touch0[0], l0 = g4.touch0[1], p1 = g4.touch1[0], l1 = g4.touch1[1], dp = (dp = p1[0] - p0[0]) * dp + (dp = p1[1] - p0[1]) * dp, dl = (dl = l1[0] - l0[0]) * dl + (dl = l1[1] - l0[1]) * dl;
        t5 = scale(t5, Math.sqrt(dp / dl));
        p3 = [(p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2];
        l3 = [(l0[0] + l1[0]) / 2, (l0[1] + l1[1]) / 2];
      } else if (g4.touch0) p3 = g4.touch0[0], l3 = g4.touch0[1];
      else return;
      g4.zoom("touch", constrain(translate(t5, p3, l3), g4.extent, translateExtent));
    }
    function touchended(event, ...args) {
      if (!this.__zooming) return;
      var g4 = gesture(this, args).event(event), touches = event.changedTouches, n2 = touches.length, i3, t5;
      nopropagation2(event);
      if (touchending) clearTimeout(touchending);
      touchending = setTimeout(function() {
        touchending = null;
      }, touchDelay);
      for (i3 = 0; i3 < n2; ++i3) {
        t5 = touches[i3];
        if (g4.touch0 && g4.touch0[2] === t5.identifier) delete g4.touch0;
        else if (g4.touch1 && g4.touch1[2] === t5.identifier) delete g4.touch1;
      }
      if (g4.touch1 && !g4.touch0) g4.touch0 = g4.touch1, delete g4.touch1;
      if (g4.touch0) g4.touch0[1] = this.__zoom.invert(g4.touch0[0]);
      else {
        g4.end();
        if (g4.taps === 2) {
          t5 = pointer(t5, this);
          if (Math.hypot(touchfirst[0] - t5[0], touchfirst[1] - t5[1]) < tapDistance) {
            var p3 = select(this).on("dblclick.zoom");
            if (p3) p3.apply(this, arguments);
          }
        }
      }
    }
    zoom4.wheelDelta = function(_3) {
      return arguments.length ? (wheelDelta = typeof _3 === "function" ? _3 : constant5(+_3), zoom4) : wheelDelta;
    };
    zoom4.filter = function(_3) {
      return arguments.length ? (filter2 = typeof _3 === "function" ? _3 : constant5(!!_3), zoom4) : filter2;
    };
    zoom4.touchable = function(_3) {
      return arguments.length ? (touchable = typeof _3 === "function" ? _3 : constant5(!!_3), zoom4) : touchable;
    };
    zoom4.extent = function(_3) {
      return arguments.length ? (extent = typeof _3 === "function" ? _3 : constant5([[+_3[0][0], +_3[0][1]], [+_3[1][0], +_3[1][1]]]), zoom4) : extent;
    };
    zoom4.scaleExtent = function(_3) {
      return arguments.length ? (scaleExtent[0] = +_3[0], scaleExtent[1] = +_3[1], zoom4) : [scaleExtent[0], scaleExtent[1]];
    };
    zoom4.translateExtent = function(_3) {
      return arguments.length ? (translateExtent[0][0] = +_3[0][0], translateExtent[1][0] = +_3[1][0], translateExtent[0][1] = +_3[0][1], translateExtent[1][1] = +_3[1][1], zoom4) : [[translateExtent[0][0], translateExtent[0][1]], [translateExtent[1][0], translateExtent[1][1]]];
    };
    zoom4.constrain = function(_3) {
      return arguments.length ? (constrain = _3, zoom4) : constrain;
    };
    zoom4.duration = function(_3) {
      return arguments.length ? (duration = +_3, zoom4) : duration;
    };
    zoom4.interpolate = function(_3) {
      return arguments.length ? (interpolate2 = _3, zoom4) : interpolate2;
    };
    zoom4.on = function() {
      var value2 = listeners.on.apply(listeners, arguments);
      return value2 === listeners ? zoom4 : value2;
    };
    zoom4.clickDistance = function(_3) {
      return arguments.length ? (clickDistance2 = (_3 = +_3) * _3, zoom4) : Math.sqrt(clickDistance2);
    };
    zoom4.tapDistance = function(_3) {
      return arguments.length ? (tapDistance = +_3, zoom4) : tapDistance;
    };
    return zoom4;
  }

  // node_modules/.pnpm/preact@11.2.0/node_modules/preact/dist/preact.mjs
  var n;
  var t;
  var r;
  var u;
  var i;
  var f;
  var o;
  var e;
  var l;
  var c2;
  var a2;
  var s;
  var h = /* @__PURE__ */ Symbol.for("pv");
  var p = {};
  var y2 = [];
  var v = /^m(i|n|o|s|text|space)$/;
  var w = Array.isArray;
  var d = y2.slice;
  var _ = Object.assign;
  function g(n2) {
    n2 && n2.parentNode && n2.remove();
  }
  function k(n2, t5, r3) {
    var u3, i3, f4, o4 = {}, e3 = arguments.length;
    for (f4 in t5) "key" == f4 ? u3 = t5[f4] : "ref" == f4 && "function" != typeof n2 ? i3 = t5[f4] : o4[f4] = t5[f4];
    return e3 > 2 && (o4.children = e3 > 3 ? d.call(arguments, 2) : r3), m2(n2, o4, u3, i3, null);
  }
  function m2(r3, u3, i3, f4, o4) {
    var e3 = { type: r3, props: u3, key: i3, ref: f4, __k: null, __: null, __b: 0, __e: null, __c: null, constructor: h, __v: o4 || ++t, __i: -1, __u: 0 };
    return !o4 && n.vnode && n.vnode(e3), e3;
  }
  function $(n2) {
    return n2.children;
  }
  function x2(n2, t5) {
    this.props = n2, this.context = t5, this.__g = 0;
  }
  function S(n2, t5) {
    if (null == t5) return n2.__ && S(n2.__, n2.__i + 1);
    for (var r3; t5 < n2.__k.length; t5++) if ((r3 = n2.__k[t5]) && r3.__e) return r3.__e;
    return "function" != typeof n2.type || n2.props.__P ? null : S(n2);
  }
  function C2(t5) {
    var r3, u3 = t5.__v, i3 = u3.__e, f4 = [], o4 = [], e3 = t5.__P;
    e3 && ((r3 = _({ constructor: h }, u3)).__v = u3.__v + 1, n.vnode && n.vnode(r3), z(e3, r3, u3, t5.__n, e3.namespaceURI, 32 & u3.__u ? [i3] : null, f4, i3 || S(u3), 32 & u3.__u, o4), r3.__v = u3.__v, r3.__.__k[r3.__i] = r3, E2(f4, r3, o4), u3.__ = u3.__e = null, r3.__e != i3 && j(r3));
  }
  function j(n2) {
    if ((n2 = n2.__) && n2.__c && !n2.props.__P) return n2.__e = null, n2.__k.some(function(t5) {
      return t5 && (n2.__e = t5.__e);
    }), j(n2);
  }
  function L(t5) {
    (8 & t5.__g || (t5.__g |= 8, u.push(t5), f++)) && i == n.debounceRendering || ((i = n.debounceRendering) || queueMicrotask)(H);
  }
  function H() {
    try {
      for (var n2, t5 = 1; u.length; ) u.length > t5 && u.sort(o), n2 = u.shift(), t5 = u.length, 8 & n2.__g && C2(n2);
    } finally {
      (f = u.length) && (i || queueMicrotask)(H);
    }
  }
  function I(n2, t5, r3, u3, i3, f4, o4, e3, l3, c4, a6) {
    var s4, h3, v3, w2, d3, _3, g4 = u3.__k || y2, k4 = t5.length;
    for (l3 = q(r3, t5, g4, l3, k4), s4 = 0; s4 < k4; s4++) null != (v3 = r3.__k[s4]) && (h3 = ~v3.__i && g4[v3.__i] || p, v3.__i = s4, _3 = z(n2, v3, h3, i3, f4, o4, e3, l3, c4, a6), w2 = v3.__e, (h3.ref != v3.ref || 8 & h3.__u) && (h3.ref && G(h3.ref, null, v3, h3), v3.ref && a6.push(v3.ref, v3.__c || w2, v3)), d3 = d3 || w2, 4 & v3.__u ? (l3 = A2(v3, l3, n2, !h3.__v), h3.__e && (h3.__e = null)) : "function" == typeof v3.type && void 0 !== _3 ? l3 = _3 : w2 && (l3 = w2.nextSibling), v3.__u &= -21);
    return r3.__e = d3, l3;
  }
  function q(n2, t5, r3, u3, i3) {
    var f4, o4, e3, l3, c4, a6, s4, p3, y5, v3 = r3.length, d3 = v3, _3 = 0, g4 = 0, k4 = n2.__k = Array(i3);
    for (f4 = 0; f4 < i3; f4++) null != (o4 = t5[f4]) && "boolean" != typeof o4 && "function" != typeof o4 ? ("object" != typeof o4 || o4.constructor === String ? o4 = k4[f4] = m2(null, o4) : w(o4) ? o4 = k4[f4] = m2($, { children: o4 }) : o4.constructor === h && o4.__b ? o4 = k4[f4] = m2(o4.type, o4.props, o4.key, o4.ref, o4.__v) : k4[f4] = o4, l3 = f4 + _3, o4.__ = n2, o4.__b = n2.__b + 1, e3 = null, ~(c4 = o4.__i = P(o4, r3, l3, d3)) && (d3--, (e3 = r3[c4]) && (e3.__u |= 2)), e3 && e3.__v ? (o4.__u |= 16, c4 == l3 - 1 ? _3-- : c4 == l3 + 1 ? _3++ : c4 != l3 && (c4 > l3 ? _3-- : _3++, g4 = 1)) : (~c4 || (i3 > v3 ? _3-- : i3 < v3 && _3++), "function" != typeof o4.type && (o4.__u |= 4))) : k4[f4] = null;
    if (g4) {
      for (a6 = [], s4 = [], f4 = 0; f4 < i3; f4++) if ((o4 = k4[f4]) && 16 & o4.__u) {
        for (_3 = 0, p3 = a6.length; _3 < p3; ) a6[y5 = _3 + p3 >> 1] < o4.__i ? _3 = y5 + 1 : p3 = y5;
        a6[_3] = o4.__i, s4[f4] = _3 + 1;
      }
      for (_3 = a6.length; f4--; ) s4[f4] && (s4[f4] == _3 ? _3-- : k4[f4].__u |= 4);
    }
    if (d3) for (f4 = 0; f4 < v3; f4++) !(e3 = r3[f4]) || 2 & e3.__u || (e3.__e == u3 && (u3 = S(e3)), J(e3, e3));
    return u3;
  }
  function A2(n2, t5, r3, u3) {
    var i3, f4, o4, e3;
    if ("function" == typeof n2.type) {
      if (n2.props.__P) return t5;
      if (i3 = n2.__k) for (f4 = 0; f4 < i3.length; f4++) i3[f4] && (i3[f4].__ = n2, t5 = A2(i3[f4], t5, r3, false));
      return t5;
    }
    for (t5 && !t5.parentNode && (t5 = S(n2)) && !t5.parentNode && (t5 = null), o4 = n2.__e, e3 = t5; e3 && 8 == e3.nodeType; ) e3 = e3.nextSibling;
    for (o4 != e3 && (!u3 && r3.moveBefore && o4.parentNode ? r3.moveBefore(o4, t5) : r3.insertBefore(o4, t5 || null)), t5 = o4; (t5 = t5 && t5.nextSibling) && 8 == t5.nodeType && !t5.data.startsWith("$s"); ) ;
    return t5;
  }
  function P(n2, t5, r3, u3) {
    var i3, f4 = n2.key, o4 = n2.type, e3 = t5[r3], l3 = e3 && !(2 & e3.__u);
    if (null === e3 && null == f4 || l3 && f4 == e3.key && o4 == e3.type) return r3;
    if (u3 > (l3 ? 1 : 0)) {
      for (i3 = r3 - 1; i3 >= 0; i3--) if ((e3 = t5[i3]) && !(2 & e3.__u) && f4 == e3.key && o4 == e3.type) return i3;
      for (i3 = r3 + 1; i3 < t5.length; i3++) if ((e3 = t5[i3]) && !(2 & e3.__u) && f4 == e3.key && o4 == e3.type) return i3;
    }
    return -1;
  }
  function T(n2, t5, r3) {
    null == r3 && (r3 = ""), "-" == t5[0] ? n2.setProperty(t5, r3) : n2[t5] = r3;
  }
  function N(n2, t5, r3, u3, i3) {
    var f4, o4;
    if ("style" == t5) if ("string" == typeof r3) n2.style.cssText = r3;
    else {
      if ("string" == typeof u3 && (n2.style.cssText = u3 = ""), u3) for (t5 in u3) r3 && t5 in r3 || T(n2.style, t5);
      if (r3) for (t5 in r3) u3 && r3[t5] == u3[t5] || T(n2.style, t5, r3[t5]);
    }
    else if ("o" == t5[0] && "n" == t5[1]) "function" != typeof r3 && (r3 = null), "function" != typeof u3 && (u3 = null), (n2.__e || (n2.__e = {}))[t5] = r3, r3 && u3 || (o4 = a2[t5] || (a2[t5] = V(t5)), (n2.__a || (n2.__a = {}))[t5] = c2, f4 = t5 != (t5 = t5.replace(l, "$1")), (t5 = t5.slice(2))[0] < "a" && (t5 = t5.toLowerCase()), r3 ? n2.addEventListener(t5, o4, f4) : n2.removeEventListener(t5, o4, f4));
    else {
      if ("http://www.w3.org/2000/svg" == i3) t5 = t5.replace(/xlink(H|:h)/, "h").replace(/sName$/, "s");
      else if ("width" != t5 && "height" != t5 && "href" != t5 && "list" != t5 && "form" != t5 && "tabIndex" != t5 && "download" != t5 && "rowSpan" != t5 && "colSpan" != t5 && "role" != t5 && "popover" != t5 && t5 in n2) try {
        return void (n2[t5] = null == r3 ? "" : r3);
      } catch (n3) {
      }
      if ("function" == typeof r3) return;
      null == r3 || false === r3 && "-" != t5[4] ? n2.removeAttribute(t5) : n2.setAttribute(t5, "popover" == t5 && 1 == r3 ? "" : r3);
    }
  }
  function V(t5) {
    return function(r3) {
      var u3 = this.__e;
      if (u3) {
        if (u3 = u3[t5], null == r3[e]) r3[e] = c2++;
        else if (r3[e] < this.__a[t5]) return;
        return u3(n.event ? n.event(r3) : r3);
      }
    };
  }
  function z(t5, r3, u3, i3, f4, o4, e3, l3, c4, a6) {
    var s4, p3, v3, d3, k4, b, m4, M, C4, j2, L2, H2, q2, A3, O, P2, T2, N2, V2 = r3.type;
    if (r3.constructor !== h) return null;
    128 & u3.__u && (c4 = 32 & u3.__u, s4 = u3.__c.__z) && (r3.__u |= c4, p3 = o4 = [], 8 == s4.nodeType ? l3 = B2(s4, o4) : o4.push(s4), l3 = o4[0] || l3), (s4 = n.__b) && s4(r3);
    n: if ("function" == typeof V2) {
      v3 = e3.length;
      try {
        if (M = r3.props, C4 = (s4 = V2.prototype) && s4.render, j2 = (s4 = V2.contextType) && i3[s4.__c], L2 = s4 ? j2 ? j2.props.value : s4.__ : i3, (d3 = u3.__c) ? (r3.__c = d3, 2 & d3.__g && (d3.__g |= 1)) : (C4 ? r3.__c = d3 = new V2(M, L2) : (r3.__c = d3 = new x2(M, L2), d3.constructor = V2, d3.render = K2), j2 && j2.sub(d3), d3.state || (d3.state = {}), d3.__n = i3, d3.__g |= 8, d3.__h = [], d3.__k = []), C4 && (d3.__s || (d3.__s = d3.state), V2.getDerivedStateFromProps && (d3.__s == d3.state && (d3.__s = _({}, d3.__s)), _(d3.__s, V2.getDerivedStateFromProps(M, d3.__s)))), k4 = d3.props, b = d3.state, d3.__v = r3, u3.__c) {
          if (M !== k4 && C4 && !V2.getDerivedStateFromProps && d3.componentWillReceiveProps && d3.componentWillReceiveProps(M, L2), r3.__v == u3.__v && !(8 & d3.__g) || !(4 & d3.__g) && d3.shouldComponentUpdate && false === d3.shouldComponentUpdate(M, d3.__s, L2)) {
            r3.__v != u3.__v && (d3.props = M, d3.state = d3.__s, d3.__g &= -9), r3.__e = u3.__e, r3.__k = u3.__k, r3.__k.some(function(n2) {
              n2 && (n2.__ = r3);
            }), y2.push.apply(d3.__h, d3.__k), d3.__k = [], d3.__h.length && e3.push(d3), l3 = S(u3);
            break n;
          }
          d3.componentWillUpdate && d3.componentWillUpdate(M, d3.__s, L2), C4 && d3.componentDidUpdate && d3.__h.push(function() {
            d3.componentDidUpdate(k4, b, m4);
          });
        } else C4 && !V2.getDerivedStateFromProps && d3.componentWillMount && d3.componentWillMount(), C4 && d3.componentDidMount && d3.__h.push(d3.componentDidMount);
        d3.context = L2, d3.props = M, d3.__P = t5, d3.__g &= -5, H2 = n.__r, q2 = C4 ? 25 : 0;
        do {
          d3.__g &= -9, H2 && H2(r3), s4 = d3.render(d3.props, d3.state = d3.__s, d3.context);
        } while (8 & d3.__g && ++q2 < 25);
        C4 && (y2.push.apply(d3.__h, d3.__k), d3.__k = []), d3.state = d3.__s, d3.getChildContext && (i3 = _({}, i3, d3.getChildContext())), C4 && u3.__c && d3.getSnapshotBeforeUpdate && (m4 = d3.getSnapshotBeforeUpdate(k4, b)), A3 = s4 && s4.type === $ && null == s4.key ? s4.props.children : s4, M.__P && (s4 = l3, f4 = (t5 = M.__P).namespaceURI, c4 = o4 = null, u3.props && u3.props.__P != t5 && (u3.__k.some(function(n2) {
          n2 && J(n2, n2);
        }), u3.__k = null), l3 = u3.__k ? S(u3, 0) : null), l3 = I(t5, w(A3) ? A3 : [A3], r3, u3, i3, f4, o4, e3, l3, c4, a6), M.__P && (r3.__e = null, l3 = s4), r3.__u &= -161, p3 && p3.some(g), d3.__h.length && e3.push(d3), 1 & d3.__g && (d3.__g &= -4);
      } catch (t6) {
        if (e3.length = v3, r3.__v = null, c4 || o4) if (t6 && t6.then) {
          if (r3.__u |= 128 | c4, o4) {
            for (~(T2 = o4.indexOf(l3 || void 0)) || (T2 = o4.length); (N2 = o4[T2 - 1]) && 8 == N2.nodeType; ) T2--;
            for (; T2 < o4.length; T2++) if (N2 = o4[T2]) if (o4[T2] = null, O) {
              if (N2 == P2) break;
            } else {
              if (8 != N2.nodeType) break;
              N2.data.startsWith("$s") && (P2 = B2(O = N2));
            }
          }
          if (!O) {
            for (; l3 && 8 == l3.nodeType && l3.nextSibling; ) l3 = l3.nextSibling;
            O = l3;
          }
          (s4 = B2(O = r3.__c.__z || (r3.__c.__z = O))) ? (r3.__e = O, l3 = s4) : r3.__e = l3, l3 = l3 && l3.nextSibling;
        } else o4 && o4.some(g);
        else r3.__e = u3.__e;
        r3.__k || (r3.__k = u3.__k || []), t6 && t6.then || D2(r3), n.__e(t6, r3, u3);
      }
    } else l3 = r3.__e = F(u3.__e, r3, u3, i3, f4, o4, e3, c4, a6, t5);
    return (s4 = n.diffed) && s4(r3), l3;
  }
  function B2(n2, t5) {
    if (n2 && 8 == n2.nodeType && n2.data.startsWith("$s")) for (var r3 = 1; n2 = n2.nextSibling; ) {
      if (8 == n2.nodeType) {
        if (n2.data.startsWith("$s")) r3++;
        else if (n2.data.startsWith("/$s") && !--r3) return n2;
      }
      t5 && t5.push(n2);
    }
  }
  function D2(n2) {
    n2 && (n2.__c && (n2.__c.__g |= 4), n2.__k && n2.__k.some(D2));
  }
  function E2(t5, r3, u3) {
    for (var i3 = 0; i3 < u3.length; ) G(u3[i3++], u3[i3++], u3[i3++]);
    n.__c && n.__c(r3, t5), t5.some(function(r4) {
      try {
        t5 = r4.__h, r4.__h = [], t5.some(function(n2) {
          n2.call(r4);
        });
      } catch (t6) {
        n.__e(t6, r4.__v);
      }
    });
  }
  function F(t5, r3, u3, i3, f4, o4, e3, l3, c4, a6) {
    var s4, h3, y5, _3, k4, b, m4, M, $2 = u3.props || p, x4 = r3.props, C4 = r3.type;
    if ("svg" == C4 ? f4 = "http://www.w3.org/2000/svg" : "math" == C4 ? f4 = "http://www.w3.org/1998/Math/MathML" : f4 || (f4 = "http://www.w3.org/1999/xhtml"), o4) {
      for (s4 = 0; s4 < o4.length; s4++) if ((k4 = o4[s4]) && (C4 ? k4.localName == C4 : 3 == k4.nodeType)) {
        t5 = k4, o4[s4] = null;
        break;
      }
    }
    if (!t5) {
      if (M = a6.ownerDocument || document, !C4) return M.createTextNode(x4);
      t5 = M.createElementNS(f4, C4, x4.is ? x4 : a6), l3 && (n.__m && n.__m(r3, o4), l3 = false), o4 = null;
    }
    if (C4) {
      if (a6 = "template" == C4 && t5.content || t5, o4 = "textarea" == C4 && null != x4.defaultValue ? null : o4 && d.call(a6.childNodes), !l3 && o4) for ($2 = {}, s4 = 0; s4 < t5.attributes.length; s4++) $2[(k4 = t5.attributes[s4]).name] = k4.value;
      for (s4 in $2) k4 = $2[s4], "dangerouslySetInnerHTML" == s4 ? y5 = k4 : "children" == s4 || s4 in x4 || "value" == s4 && "defaultValue" in x4 || "checked" == s4 && "defaultChecked" in x4 || N(t5, s4, null, k4, f4);
      for (s4 in x4) k4 = x4[s4], "children" == s4 ? _3 = k4 : "dangerouslySetInnerHTML" == s4 ? h3 = k4 : "value" == s4 ? b = k4 : "checked" == s4 ? m4 = k4 : l3 && "function" != typeof k4 || $2[s4] === k4 || N(t5, s4, k4, $2[s4], f4);
      h3 ? (l3 || y5 && (h3.__html == y5.__html || h3.__html == t5.innerHTML) || (t5.innerHTML = h3.__html), r3.__k = []) : (y5 && (t5.textContent = ""), ("foreignObject" == C4 || "http://www.w3.org/1998/Math/MathML" == f4 && v.test(C4)) && (f4 = "http://www.w3.org/1999/xhtml"), I(a6, w(_3) ? _3 : [_3], r3, u3, i3, f4, o4, e3, o4 ? o4[0] : u3.__k && S(u3, 0), l3, c4), o4 && o4.some(g)), l3 && "textarea" != C4 || (s4 = "value", "progress" == C4 && null == b ? t5.removeAttribute(s4) : null == b || b === t5[s4] && ("progress" != C4 || b) || N(t5, s4, b, $2[s4], f4), s4 = "checked", null != m4 && m4 != t5[s4] && N(t5, s4, m4, $2[s4], f4));
    } else $2 === x4 || l3 && t5.data == x4 || (t5.data = x4);
    return t5;
  }
  function G(t5, r3, u3, i3) {
    try {
      "function" == typeof t5 ? r3 ? r3.__x = t5(r3) || 1 : i3 && (i3 = i3.__c || i3.__e) && (r3 = i3.__x) && (i3.__x = null, "function" == typeof r3 ? r3() : t5(null)) : t5.current = r3;
    } catch (t6) {
      n.__e(t6, u3);
    }
  }
  function J(t5, r3, u3) {
    var i3, f4, o4, e3;
    if (n.unmount && n.unmount(t5), !(i3 = t5.ref) || i3.current && i3.current != t5.__e || G(i3, null, r3, t5), i3 = t5.__c) {
      if (i3.componentWillUnmount) try {
        i3.componentWillUnmount();
      } catch (t6) {
        n.__e(t6, r3);
      }
      i3.__P = i3.__n = null;
    }
    if (i3 = t5.__k) for (e3 = 0; e3 < i3.length; e3++) i3[e3] && J(i3[e3], r3, "function" != typeof t5.type || u3 && !t5.props.__P);
    !u3 && (i3 = t5.__c) && (i3 = i3.__z) && (f4 = B2(i3, o4 = [])) && (i3 == t5.__e && o4.some(g), g(f4), g(i3)), u3 || g(t5.__e), t5.__e = t5.__c = t5.__ = null;
  }
  function K2(n2, t5, r3) {
    return this.constructor(n2, r3);
  }
  function Q(t5, r3) {
    var u3, i3, f4, o4;
    n.__ && n.__(t5, r3), 9 == r3.nodeType && (r3 = r3.documentElement), i3 = (u3 = t5 && 32 & t5.__u) ? null : r3.__k, r3.__k = m2($, { children: [t5] }), f4 = [], o4 = [], z(r3, r3.__k, i3 || p, p, r3.namespaceURI, i3 ? null : r3.firstChild ? d.call(r3.childNodes) : null, f4, i3 ? i3.__e : r3.firstChild, u3, o4), E2(f4, r3.__k, o4), r3.__k.props.children = null;
  }
  n = { __e: function(n2, t5, r3, u3) {
    for (var i3, o4, e3; t5 = t5.__; ) if ((i3 = t5.__c) && !(1 & i3.__g)) {
      i3.__g |= 4;
      try {
        if ((e3 = (o4 = i3.constructor) && o4.getDerivedStateFromError) && i3.setState(o4.getDerivedStateFromError(n2)), i3.componentDidCatch && (i3.componentDidCatch(n2, u3 || {}), e3 = 1), e3 && 8 & i3.__g) return void (i3.__g |= 2);
      } catch (t6) {
        n2 = t6;
      }
    }
    throw f = 0, n2;
  } }, t = 0, r = function(n2) {
    return null != n2 && n2.constructor === h;
  }, x2.prototype.setState = function(n2, t5) {
    var r3 = this.__s;
    r3 && r3 != this.state || (r3 = this.__s = _({}, this.state)), "function" == typeof n2 && (n2 = n2(_({}, r3), this.props)), n2 && (_(r3, n2), this.__v && (t5 && this.__k.push(t5), L(this)));
  }, x2.prototype.forceUpdate = function(n2) {
    this.__v && (this.__g |= 4, n2 && this.__h.push(n2), L(this));
  }, x2.prototype.render = $, u = [], f = 0, o = function(n2, t5) {
    return n2.__v.__b - t5.__v.__b;
  }, e = /* @__PURE__ */ Symbol(), l = /(PointerCapture)$|Capture$/i, c2 = 0, a2 = {}, s = 0;

  // node_modules/.pnpm/preact@11.2.0/node_modules/preact/hooks/dist/hooks.mjs
  var t4;
  var r2;
  var u2;
  var i2;
  var o2 = Object.is;
  var f2 = 0;
  var c3 = [];
  var e2 = [];
  var a3 = n;
  var v2 = a3.__b;
  var l2 = a3.__r;
  var m3 = a3.diffed;
  var h2 = a3.__c;
  var s2 = a3.unmount;
  var p2 = a3.__;
  function y3(n2, t5) {
    a3.__h && a3.__h(r2, n2, f2 || t5), f2 = 0;
    var u3 = r2.__H || (r2.__H = { __: [], __h: [] });
    return n2 >= u3.__.length && u3.__.push({}), u3.__[n2];
  }
  function d2(n2) {
    return f2 = 1, _2(G2, n2);
  }
  function _2(n2, u3, i3) {
    var f4 = y3(t4++, 2);
    if (f4.t = n2, !f4.__c && (f4.__ = [i3 ? i3(u3) : G2(void 0, u3), function(n3) {
      var t5 = (f4.__N || f4.__)[0], r3 = f4.t(t5, n3);
      o2(t5, r3) || (f4.__N = [r3, f4.__[1]], f4.__c.setState({}));
    }], f4.__c = r2, !r2.__f)) {
      r2.__f = true;
      var c4 = r2.shouldComponentUpdate;
      r2.shouldComponentUpdate = function(n3, t5, r3) {
        var u4 = this.__H;
        if (!u4) return true;
        var i4 = false, f5 = this.props != n3;
        if (u4.__.some(function(n4) {
          n4.__N && (i4 = true, o2(n4.__[0], n4.__N[0]) || (f5 = true));
        }), c4) {
          var e3 = c4.call(this, n3, t5, r3);
          return i4 ? e3 || f5 : e3;
        }
        return !i4 || f5;
      };
    }
    return f4.__;
  }
  function g2() {
    var n2;
    do {
      for (; n2 = e2.shift(); ) try {
        C3(n2);
      } catch (t6) {
        a3.__e(t6, { __: (n2 = n2.__P) && n2.__v });
      }
      for (; n2 = c3.shift(); ) {
        var t5 = n2.__H;
        if (n2.__P && t5) try {
          t5.__h.some(C3), t5.__h.some(D3), t5.__h = [];
        } catch (r3) {
          t5.__h = [], a3.__e(r3, n2.__v);
        }
      }
    } while (e2.length);
  }
  a3.__b = function(n2) {
    r2 = null, v2 && v2(n2);
  }, a3.__ = function(n2, t5) {
    n2 && t5.__k && t5.__k.__m && (n2.__m = t5.__k.__m), p2 && p2(n2, t5);
  }, a3.__r = function(n2) {
    l2 && l2(n2), t4 = 0;
    var i3 = (r2 = n2.__c).__H;
    i3 && (u2 == r2 ? r2.__h = [] : (i3.__h.some(C3), i3.__h.some(D3), t4 = 0), i3.__h = [], i3.__.some(function(n3) {
      n3.__N && (n3.__ = n3.__N), n3.u = n3.__N = void 0;
    })), u2 = r2;
  }, a3.diffed = function(n2) {
    m3 && m3(n2);
    var t5 = n2.__c;
    t5 && t5.__H && (t5.__H.__h.length && B3(c3.push(t5)), t5.__H.__.some(function(n3) {
      n3.u && (n3.__H = n3.u);
    })), u2 = r2 = null;
  }, a3.__c = function(n2, t5) {
    t5.some(function(n3) {
      try {
        n3.__h.some(C3), n3.__h = n3.__h.filter(function(n4) {
          return !n4.__ || D3(n4);
        });
      } catch (t6) {
        n3.__h = [function() {
          throw t6;
        }];
      }
    }), h2 && h2(n2, t5);
  }, a3.unmount = function(n2) {
    s2 && s2(n2);
    var t5, r3, u3 = n2.__c;
    u3 && u3.__H && (u3.__H.__.some(function(u4) {
      try {
        if (u4.__P && u4.__c) {
          if (void 0 === r3) {
            for (r3 = n2.__; r3 && (!r3.__c || !r3.__c.__P); ) r3 = r3.__;
            r3 = r3 && r3.__c;
          }
          u4.__P = r3, B3(e2.push(u4));
        } else C3(u4);
      } catch (n3) {
        t5 = n3;
      }
    }), u3.__H = void 0, t5 && a3.__e(t5, u3.__v));
  };
  var k2 = "function" == typeof requestAnimationFrame;
  function z2(n2) {
    var t5, r3 = function() {
      clearTimeout(u3), k2 && cancelAnimationFrame(t5), setTimeout(n2);
    }, u3 = setTimeout(r3, 35);
    k2 && (t5 = requestAnimationFrame(r3));
  }
  function B3(n2) {
    1 != n2 && i2 == a3.requestAnimationFrame || ((i2 = a3.requestAnimationFrame) || z2)(g2);
  }
  function C3(n2) {
    var t5 = r2, u3 = n2.__c;
    "function" == typeof u3 && (n2.__c = void 0, u3()), r2 = t5;
  }
  function D3(n2) {
    var t5 = r2;
    n2.__c = n2.__(), r2 = t5;
  }
  function G2(n2, t5) {
    return "function" == typeof t5 ? t5(n2) : t5;
  }

  // frontend/src/lib.ts
  var targetProject = (r3) => r3.target_project ?? r3.project;
  var eventMatchesNode = (d3, ev, name) => d3.name === name && (!ev.project || !d3.project || d3.project === ev.project);
  var shouldRefetchGraph = (events, previousPassTs, currentPassTs) => events.some((ev) => ev.kind !== "read") || previousPassTs !== void 0 && previousPassTs !== currentPassTs;
  var filterEntities = (entities, { project = "", types = /* @__PURE__ */ new Set(), statuses = /* @__PURE__ */ new Set() }) => entities.filter((e3) => (!project || e3.project === project) && (!types.size || types.has(e3.entity_type)) && (statuses.size ? statuses.has(e3.status) : e3.status !== "archived"));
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
    for (const r3 of relations) {
      const out = r3.project === project && r3.source === name;
      if (!out && !(targetProject(r3) === project && r3.target === name)) continue;
      const direction = out ? "out" : "in", key = r3.relation_type + "\0" + direction;
      if (!groups.has(key)) groups.set(key, { type: r3.relation_type, direction, names: [] });
      groups.get(key).names.push(out ? { project: targetProject(r3), name: r3.target } : { project: r3.project, name: r3.source });
    }
    return [...groups.values()].map((g4) => ({ ...g4, names: g4.names.sort((a6, b) => a6.name.localeCompare(b.name) || a6.project.localeCompare(b.project)) })).sort((a6, b) => a6.type.localeCompare(b.type) || a6.direction.localeCompare(b.direction));
  };
  var EGO_MAX_NODES = 60;
  var egoGraph = (relations, project, name, hops = 1, max = EGO_MAX_NODES) => {
    const own = relations.filter((r3) => r3.project === project), kept = /* @__PURE__ */ new Set([name]);
    let frontier = [name], truncated = false;
    for (let hop = 0; hop < hops && frontier.length && !truncated; hop++) {
      const next = [];
      for (const node of frontier) for (const r3 of own) {
        const other = r3.source === node ? r3.target : r3.target === node ? r3.source : null;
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
    return { nodes: [...kept], links: own.filter((r3) => kept.has(r3.source) && kept.has(r3.target)), truncated };
  };
  var hitProvenances = (hit) => [...new Set((hit.observations || []).map((o4) => o4.provenance || "unknown"))];
  var facetCounts = (items, values) => {
    const counts = /* @__PURE__ */ new Map();
    for (const item of items) for (const v3 of new Set(values(item))) if (v3) counts.set(v3, (counts.get(v3) || 0) + 1);
    return [...counts].sort((a6, b) => b[1] - a6[1] || a6[0].localeCompare(b[0]));
  };
  var filterByProvenance = (hits, provenances) => provenances.size ? hits.filter((h3) => hitProvenances(h3).some((p3) => provenances.has(p3))) : hits;
  var OPEN_STATUSES = /* @__PURE__ */ new Set(["in-progress", "blocked"]);
  var openWork = (entities, project = "") => {
    const groups = /* @__PURE__ */ new Map();
    entities.filter((e3) => OPEN_STATUSES.has(e3.status) && (!project || e3.project === project)).sort((a6, b) => (a6.updated_at || "").localeCompare(b.updated_at || "")).forEach((e3) => {
      if (!groups.has(e3.project)) groups.set(e3.project, []);
      groups.get(e3.project).push(e3);
    });
    return [...groups].map(([name, list]) => ({ project: name, entities: list })).sort((a6, b) => a6.project.localeCompare(b.project));
  };
  var moveSelection = (index2, delta, length) => {
    if (!length) return -1;
    if (index2 < 0) return delta > 0 ? 0 : length - 1;
    return Math.min(length - 1, Math.max(0, index2 + delta));
  };
  var escapeHtml = (text) => String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;");
  function formatDuration(seconds) {
    const s4 = Math.max(0, Math.round(seconds));
    if (s4 < 60) return `${s4}s`;
    const m4 = Math.round(s4 / 60);
    if (m4 < 60) return `${m4}m`;
    const h3 = Math.floor(m4 / 60);
    return `${h3}h ${m4 % 60}m`;
  }
  function settleLayout(sim, budgetMs, now2 = () => performance.now()) {
    const end = now2() + budgetMs;
    while (sim.alpha() >= sim.alphaMin()) {
      if (now2() >= end) return false;
      sim.tick();
    }
    return true;
  }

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
  function renderDream(d3) {
    const tiers = d3.tiers || {};
    const anyEnabled = d3.available && Object.values(tiers).some((c4) => c4?.enabled);
    const head = document.getElementById("dream-head");
    head.classList.toggle("on", !!anyEnabled);
    head.classList.toggle("running", !!d3.running);
    document.getElementById("dream-state").textContent = anyEnabled ? "dream · on" : "dream · off";
    document.getElementById("dream-idle").textContent = d3.running ? `${d3.running} running` : `idle ${formatDuration(d3.idle_seconds)}`;
    const body = document.getElementById("dream-body");
    const lines = [];
    const lightEnabled = !!tiers.light?.enabled;
    const heavyEnabled = !!tiers.heavy?.enabled;
    const lightButton = document.getElementById("dream-run-light");
    const heavyButton = document.getElementById("dream-run-heavy");
    lightButton.disabled = !lightEnabled;
    heavyButton.disabled = !heavyEnabled;
    lightButton.title = d3.available ? lightEnabled ? "Run a light dream pass now" : "Enable with dream_enabled = true in the mcp-memory config file and restart mcp-memory" : "Dream status unavailable. Set dream_enabled = true in the mcp-memory config file, then restart mcp-memory";
    heavyButton.title = d3.available ? heavyEnabled ? "Run a heavy dream pass now" : "Enable with dream_heavy_enabled = true in the mcp-memory config file and restart mcp-memory" : "Dream status unavailable. Set dream_heavy_enabled = true in the mcp-memory config file, then restart mcp-memory";
    const tierLines = ["light", "heavy"].map((n2) => tierLine(n2, tiers[n2], d3.idle_seconds)).join("");
    if (tierLines) {
      lines.push(tierLines);
    } else if (!d3.available) {
      lines.push(`<div class="line">No dream pass has run yet.</div>`);
    } else {
      lines.push(`<div class="line">Curation is off (opt-in).</div>`);
    }
    const lp = d3.last_pass;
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
        const parts = Object.entries(counts).map(([label, n2]) => `${n2} ${label}`);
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
      const d3 = await getJson("/api/dream");
      const passTs = d3.last_pass ? d3.last_pass.ts : null;
      if (shouldRefetchGraph([], lastPassTs, passTs)) hooks.onPassChanged();
      lastPassTs = passTs;
      renderDream(d3);
    } catch {
    }
  }
  var dreamButtons = () => [...document.querySelectorAll("#dream-actions button")];
  async function triggerDream(tier) {
    const msg = document.getElementById("dream-action-msg");
    msg.textContent = "";
    for (const b of dreamButtons()) b.disabled = true;
    try {
      const { body: data } = await postJson("/api/dream/trigger", { tier });
      if (!data.started) msg.textContent = data.reason || "could not start";
      await fetchDream();
    } catch {
      msg.textContent = "could not start";
    } finally {
      for (const b of dreamButtons()) b.disabled = false;
    }
  }
  var hooks;
  function initDream(dreamHooks) {
    hooks = dreamHooks;
    document.getElementById("dream-body").onclick = (e3) => {
      const row = e3.target.closest(".dm");
      if (row) hooks.onSelect(row.dataset.project, row.dataset.name);
    };
    for (const b of dreamButtons()) b.onclick = () => triggerDream(b.dataset.tier);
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
  function renderEval(d3) {
    document.getElementById("eval-qc").textContent = `@${d3.k}`;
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
      val.textContent = (d3[key] || 0).toFixed(2);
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

  // node_modules/.pnpm/d3-array@3.2.5/node_modules/d3-array/dist/d3-array.mjs
  function ascending2(a6, b) {
    return a6 == null || b == null ? NaN : a6 < b ? -1 : a6 > b ? 1 : a6 >= b ? 0 : NaN;
  }
  function descending(a6, b) {
    return a6 == null || b == null ? NaN : b < a6 ? -1 : b > a6 ? 1 : b >= a6 ? 0 : NaN;
  }
  function bisector(f4) {
    let compare1, compare2, delta;
    if (f4.length !== 2) {
      compare1 = ascending2;
      compare2 = (d3, x4) => ascending2(f4(d3), x4);
      delta = (d3, x4) => f4(d3) - x4;
    } else {
      compare1 = f4 === ascending2 || f4 === descending ? f4 : zero2;
      compare2 = f4;
      delta = f4;
    }
    function left(a6, x4, lo = 0, hi = a6.length) {
      if (lo < hi) {
        if (compare1(x4, x4) !== 0) return hi;
        do {
          const mid = lo + hi >>> 1;
          if (compare2(a6[mid], x4) < 0) lo = mid + 1;
          else hi = mid;
        } while (lo < hi);
      }
      return lo;
    }
    function right(a6, x4, lo = 0, hi = a6.length) {
      if (lo < hi) {
        if (compare1(x4, x4) !== 0) return hi;
        do {
          const mid = lo + hi >>> 1;
          if (compare2(a6[mid], x4) <= 0) lo = mid + 1;
          else hi = mid;
        } while (lo < hi);
      }
      return lo;
    }
    function center2(a6, x4, lo = 0, hi = a6.length) {
      const i3 = left(a6, x4, lo, hi - 1);
      return i3 > lo && delta(a6[i3 - 1], x4) > -delta(a6[i3], x4) ? i3 - 1 : i3;
    }
    return { left, center: center2, right };
  }
  function zero2() {
    return 0;
  }
  function number2(x4) {
    return x4 === null ? NaN : +x4;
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
  function blurh(blur, T2, S2, w2, h3) {
    for (let y5 = 0, n2 = w2 * h3; y5 < n2; ) {
      blur(T2, S2, y5, y5 += w2, 1);
    }
  }
  function blurv(blur, T2, S2, w2, h3) {
    for (let x4 = 0, n2 = w2 * h3; x4 < w2; ++x4) {
      blur(T2, S2, x4, x4 + n2, w2);
    }
  }
  function blurfImage(radius) {
    const blur = blurf(radius);
    return (T2, S2, start2, stop, step) => {
      start2 <<= 2, stop <<= 2, step <<= 2;
      blur(T2, S2, start2 + 0, stop + 0, step);
      blur(T2, S2, start2 + 1, stop + 1, step);
      blur(T2, S2, start2 + 2, stop + 2, step);
      blur(T2, S2, start2 + 3, stop + 3, step);
    };
  }
  function blurf(radius) {
    const radius0 = Math.floor(radius);
    if (radius0 === radius) return bluri(radius);
    const t5 = radius - radius0;
    const w2 = 2 * radius + 1;
    return (T2, S2, start2, stop, step) => {
      if (!((stop -= step) >= start2)) return;
      let sum = radius0 * S2[start2];
      const s0 = step * radius0;
      const s1 = s0 + step;
      for (let i3 = start2, j2 = start2 + s0; i3 < j2; i3 += step) {
        sum += S2[Math.min(stop, i3)];
      }
      for (let i3 = start2, j2 = stop; i3 <= j2; i3 += step) {
        sum += S2[Math.min(stop, i3 + s0)];
        T2[i3] = (sum + t5 * (S2[Math.max(start2, i3 - s1)] + S2[Math.min(stop, i3 + s1)])) / w2;
        sum -= S2[Math.max(start2, i3 - s0)];
      }
    };
  }
  function bluri(radius) {
    const w2 = 2 * radius + 1;
    return (T2, S2, start2, stop, step) => {
      if (!((stop -= step) >= start2)) return;
      let sum = radius * S2[start2];
      const s4 = step * radius;
      for (let i3 = start2, j2 = start2 + s4; i3 < j2; i3 += step) {
        sum += S2[Math.min(stop, i3)];
      }
      for (let i3 = start2, j2 = stop; i3 <= j2; i3 += step) {
        sum += S2[Math.min(stop, i3 + s4)];
        T2[i3] = sum / w2;
        sum -= S2[Math.max(start2, i3 - s4)];
      }
    };
  }
  var array2 = Array.prototype;
  var slice = array2.slice;
  var e10 = Math.sqrt(50);
  var e5 = Math.sqrt(10);
  var e22 = Math.sqrt(2);
  function tickSpec(start2, stop, count) {
    const step = (stop - start2) / Math.max(0, count), power = Math.floor(Math.log10(step)), error = step / Math.pow(10, power), factor = error >= e10 ? 10 : error >= e5 ? 5 : error >= e22 ? 2 : 1;
    let i1, i22, inc;
    if (power < 0) {
      inc = Math.pow(10, -power) / factor;
      i1 = Math.round(start2 * inc);
      i22 = Math.round(stop * inc);
      if (i1 / inc < start2) ++i1;
      if (i22 / inc > stop) --i22;
      inc = -inc;
    } else {
      inc = Math.pow(10, power) * factor;
      i1 = Math.round(start2 / inc);
      i22 = Math.round(stop / inc);
      if (i1 * inc < start2) ++i1;
      if (i22 * inc > stop) --i22;
    }
    if (i22 < i1 && 0.5 <= count && count < 2) return tickSpec(start2, stop, count * 2);
    return [i1, i22, inc];
  }
  function ticks(start2, stop, count) {
    stop = +stop, start2 = +start2, count = +count;
    if (!(count > 0)) return [];
    if (start2 === stop) return [start2];
    const reverse = stop < start2, [i1, i22, inc] = reverse ? tickSpec(stop, start2, count) : tickSpec(start2, stop, count);
    if (!(i22 >= i1)) return [];
    const n2 = i22 - i1 + 1, ticks2 = new Array(n2);
    if (reverse) {
      if (inc < 0) for (let i3 = 0; i3 < n2; ++i3) ticks2[i3] = (i22 - i3) / -inc;
      else for (let i3 = 0; i3 < n2; ++i3) ticks2[i3] = (i22 - i3) * inc;
    } else {
      if (inc < 0) for (let i3 = 0; i3 < n2; ++i3) ticks2[i3] = (i1 + i3) / -inc;
      else for (let i3 = 0; i3 < n2; ++i3) ticks2[i3] = (i1 + i3) * inc;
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
      let m4 = i1 - (i0 = +i0);
      while (m4) {
        const i3 = random() * m4-- | 0, t5 = array4[m4 + i0];
        array4[m4 + i0] = array4[i3 + i0];
        array4[i3 + i0] = t5;
      }
      return array4;
    };
  }

  // node_modules/.pnpm/d3-format@3.1.3/node_modules/d3-format/dist/d3-format.mjs
  function formatDecimal(x4) {
    return Math.abs(x4 = Math.round(x4)) >= 1e21 ? x4.toLocaleString("en").replace(/,/g, "") : x4.toString(10);
  }
  function formatDecimalParts(x4, p3) {
    if (!isFinite(x4) || x4 === 0) return null;
    var i3 = (x4 = p3 ? x4.toExponential(p3 - 1) : x4.toExponential()).indexOf("e"), coefficient = x4.slice(0, i3);
    return [
      coefficient.length > 1 ? coefficient[0] + coefficient.slice(2) : coefficient,
      +x4.slice(i3 + 1)
    ];
  }
  function exponent2(x4) {
    return x4 = formatDecimalParts(Math.abs(x4)), x4 ? x4[1] : NaN;
  }
  function formatGroup(grouping, thousands) {
    return function(value2, width2) {
      var i3 = value2.length, t5 = [], j2 = 0, g4 = grouping[0], length = 0;
      while (i3 > 0 && g4 > 0) {
        if (length + g4 + 1 > width2) g4 = Math.max(1, width2 - length);
        t5.push(value2.substring(i3 -= g4, i3 + g4));
        if ((length += g4 + 1) > width2) break;
        g4 = grouping[j2 = (j2 + 1) % grouping.length];
      }
      return t5.reverse().join(thousands);
    };
  }
  function formatNumerals(numerals) {
    return function(value2) {
      return value2.replace(/[0-9]/g, function(i3) {
        return numerals[+i3];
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
  function formatTrim(s4) {
    out: for (var n2 = s4.length, i3 = 1, i0 = -1, i1; i3 < n2; ++i3) {
      switch (s4[i3]) {
        case ".":
          i0 = i1 = i3;
          break;
        case "0":
          if (i0 === 0) i0 = i3;
          i1 = i3;
          break;
        default:
          if (!+s4[i3]) break out;
          if (i0 > 0) i0 = 0;
          break;
      }
    }
    return i0 > 0 ? s4.slice(0, i0) + s4.slice(i1 + 1) : s4;
  }
  var prefixExponent;
  function formatPrefixAuto(x4, p3) {
    var d3 = formatDecimalParts(x4, p3);
    if (!d3) return prefixExponent = void 0, x4.toPrecision(p3);
    var coefficient = d3[0], exponent3 = d3[1], i3 = exponent3 - (prefixExponent = Math.max(-8, Math.min(8, Math.floor(exponent3 / 3))) * 3) + 1, n2 = coefficient.length;
    return i3 === n2 ? coefficient : i3 > n2 ? coefficient + new Array(i3 - n2 + 1).join("0") : i3 > 0 ? coefficient.slice(0, i3) + "." + coefficient.slice(i3) : "0." + new Array(1 - i3).join("0") + formatDecimalParts(x4, Math.max(0, p3 + i3 - 1))[0];
  }
  function formatRounded(x4, p3) {
    var d3 = formatDecimalParts(x4, p3);
    if (!d3) return x4 + "";
    var coefficient = d3[0], exponent3 = d3[1];
    return exponent3 < 0 ? "0." + new Array(-exponent3).join("0") + coefficient : coefficient.length > exponent3 + 1 ? coefficient.slice(0, exponent3 + 1) + "." + coefficient.slice(exponent3 + 1) : coefficient + new Array(exponent3 - coefficient.length + 2).join("0");
  }
  var formatTypes = {
    "%": (x4, p3) => (x4 * 100).toFixed(p3),
    "b": (x4) => Math.round(x4).toString(2),
    "c": (x4) => x4 + "",
    "d": formatDecimal,
    "e": (x4, p3) => x4.toExponential(p3),
    "f": (x4, p3) => x4.toFixed(p3),
    "g": (x4, p3) => x4.toPrecision(p3),
    "o": (x4) => Math.round(x4).toString(8),
    "p": (x4, p3) => formatRounded(x4 * 100, p3),
    "r": formatRounded,
    "s": formatPrefixAuto,
    "X": (x4) => Math.round(x4).toString(16).toUpperCase(),
    "x": (x4) => Math.round(x4).toString(16)
  };
  function identity3(x4) {
    return x4;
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
        var valuePrefix = prefix, valueSuffix = suffix, i3, n2, c4;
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
            i3 = -1, n2 = value2.length;
            while (++i3 < n2) {
              if (c4 = value2.charCodeAt(i3), 48 > c4 || c4 > 57) {
                valueSuffix = (c4 === 46 ? decimal + value2.slice(i3 + 1) : value2.slice(i3)) + valueSuffix;
                value2 = value2.slice(0, i3);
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
      var e3 = Math.max(-8, Math.min(8, Math.floor(exponent2(value2) / 3))) * 3, k4 = Math.pow(10, -e3), f4 = newFormat((specifier = formatSpecifier(specifier), specifier.type = "f", specifier), { suffix: prefixes[8 + e3 / 3] });
      return function(value3) {
        return f4(k4 * value3);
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
  function constants(x4) {
    return function() {
      return x4;
    };
  }
  function number$1(x4) {
    return +x4;
  }
  var unit = [0, 1];
  function identity$1(x4) {
    return x4;
  }
  function normalize(a6, b) {
    return (b -= a6 = +a6) ? function(x4) {
      return (x4 - a6) / b;
    } : constants(isNaN(b) ? NaN : 0.5);
  }
  function clamper(a6, b) {
    var t5;
    if (a6 > b) t5 = a6, a6 = b, b = t5;
    return function(x4) {
      return Math.max(a6, Math.min(b, x4));
    };
  }
  function bimap(domain, range2, interpolate2) {
    var d0 = domain[0], d1 = domain[1], r0 = range2[0], r1 = range2[1];
    if (d1 < d0) d0 = normalize(d1, d0), r0 = interpolate2(r1, r0);
    else d0 = normalize(d0, d1), r0 = interpolate2(r0, r1);
    return function(x4) {
      return r0(d0(x4));
    };
  }
  function polymap(domain, range2, interpolate2) {
    var j2 = Math.min(domain.length, range2.length) - 1, d3 = new Array(j2), r3 = new Array(j2), i3 = -1;
    if (domain[j2] < domain[0]) {
      domain = domain.slice().reverse();
      range2 = range2.slice().reverse();
    }
    while (++i3 < j2) {
      d3[i3] = normalize(domain[i3], domain[i3 + 1]);
      r3[i3] = interpolate2(range2[i3], range2[i3 + 1]);
    }
    return function(x4) {
      var i4 = bisectRight(domain, x4, 1, j2) - 1;
      return r3[i4](d3[i4](x4));
    };
  }
  function copy$1(source, target) {
    return target.domain(source.domain()).range(source.range()).interpolate(source.interpolate()).clamp(source.clamp()).unknown(source.unknown());
  }
  function transformer$2() {
    var domain = unit, range2 = unit, interpolate$1 = value, transform2, untransform, unknown, clamp = identity$1, piecewise2, output, input;
    function rescale() {
      var n2 = Math.min(domain.length, range2.length);
      if (clamp !== identity$1) clamp = clamper(domain[0], domain[n2 - 1]);
      piecewise2 = n2 > 2 ? polymap : bimap;
      output = input = null;
      return scale;
    }
    function scale(x4) {
      return x4 == null || isNaN(x4 = +x4) ? unknown : (output || (output = piecewise2(domain.map(transform2), range2, interpolate$1)))(transform2(clamp(x4)));
    }
    scale.invert = function(y5) {
      return clamp(untransform((input || (input = piecewise2(range2, domain.map(transform2), number)))(y5)));
    };
    scale.domain = function(_3) {
      return arguments.length ? (domain = Array.from(_3, number$1), rescale()) : domain.slice();
    };
    scale.range = function(_3) {
      return arguments.length ? (range2 = Array.from(_3), rescale()) : range2.slice();
    };
    scale.rangeRound = function(_3) {
      return range2 = Array.from(_3), interpolate$1 = round, rescale();
    };
    scale.clamp = function(_3) {
      return arguments.length ? (clamp = _3 ? true : identity$1, rescale()) : clamp !== identity$1;
    };
    scale.interpolate = function(_3) {
      return arguments.length ? (interpolate$1 = _3, rescale()) : interpolate$1;
    };
    scale.unknown = function(_3) {
      return arguments.length ? (unknown = _3, scale) : unknown;
    };
    return function(t5, u3) {
      transform2 = t5, untransform = u3;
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
      var d3 = domain();
      return ticks(d3[0], d3[d3.length - 1], count == null ? 10 : count);
    };
    scale.tickFormat = function(count, specifier) {
      var d3 = domain();
      return tickFormat(d3[0], d3[d3.length - 1], count == null ? 10 : count, specifier);
    };
    scale.nice = function(count) {
      if (count == null) count = 10;
      var d3 = domain();
      var i0 = 0;
      var i1 = d3.length - 1;
      var start2 = d3[i0];
      var stop = d3[i1];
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
          d3[i0] = start2;
          d3[i1] = stop;
          return domain(d3);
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
    for (let i3 = 1, n2 = strings.length; i3 < n2; ++i3) {
      this._ += arguments[i3] + strings[i3];
    }
  }
  function appendRound(digits) {
    let d3 = Math.floor(digits);
    if (!(d3 >= 0)) throw new Error(`invalid digits: ${digits}`);
    if (d3 > 15) return append;
    const k4 = 10 ** d3;
    return function(strings) {
      this._ += strings[0];
      for (let i3 = 1, n2 = strings.length; i3 < n2; ++i3) {
        this._ += Math.round(arguments[i3] * k4) / k4 + strings[i3];
      }
    };
  }
  function equal(x0, y0, x1, y1) {
    return x0 === x1 && y0 === y1;
  }
  function equalRound(digits) {
    const d3 = Math.floor(digits);
    if (!(d3 <= 15)) return equal;
    const k4 = 10 ** d3;
    const r3 = function(value2) {
      return Math.round(value2 * k4);
    };
    return function(x0, y0, x1, y1) {
      return r3(x0) === r3(x1) && r3(y0) === r3(y1);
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
    moveTo(x4, y5) {
      this._append`M${this._x0 = this._x1 = +x4},${this._y0 = this._y1 = +y5}`;
    }
    closePath() {
      if (this._x1 !== null) {
        this._x1 = this._x0, this._y1 = this._y0;
        this._append`Z`;
      }
    }
    lineTo(x4, y5) {
      this._append`L${this._x1 = +x4},${this._y1 = +y5}`;
    }
    quadraticCurveTo(x1, y1, x4, y5) {
      this._append`Q${+x1},${+y1},${this._x1 = +x4},${this._y1 = +y5}`;
    }
    bezierCurveTo(x1, y1, x22, y22, x4, y5) {
      this._append`C${+x1},${+y1},${+x22},${+y22},${this._x1 = +x4},${this._y1 = +y5}`;
    }
    arcTo(x1, y1, x22, y22, r3) {
      x1 = +x1, y1 = +y1, x22 = +x22, y22 = +y22, r3 = +r3;
      if (r3 < 0) throw new Error(`negative radius: ${r3}`);
      let x0 = this._x1, y0 = this._y1, x21 = x22 - x1, y21 = y22 - y1, x01 = x0 - x1, y01 = y0 - y1, l01_2 = x01 * x01 + y01 * y01;
      if (this._x1 === null) {
        this._append`M${this._x1 = x1},${this._y1 = y1}`;
      } else if (!(l01_2 > epsilon)) ;
      else if (!(Math.abs(y01 * x21 - y21 * x01) > epsilon) || !r3) {
        this._append`L${this._x1 = x1},${this._y1 = y1}`;
      } else {
        let x20 = x22 - x0, y20 = y22 - y0, l21_2 = x21 * x21 + y21 * y21, l20_2 = x20 * x20 + y20 * y20, l21 = Math.sqrt(l21_2), l01 = Math.sqrt(l01_2), l3 = r3 * Math.tan((pi2 - Math.acos((l21_2 + l01_2 - l20_2) / (2 * l21 * l01))) / 2), t01 = l3 / l01, t21 = l3 / l21;
        if (Math.abs(t01 - 1) > epsilon) {
          this._append`L${x1 + t01 * x01},${y1 + t01 * y01}`;
        }
        this._append`A${r3},${r3},0,0,${+(y01 * x20 > x01 * y20)},${this._x1 = x1 + t21 * x21},${this._y1 = y1 + t21 * y21}`;
      }
    }
    arc(x4, y5, r3, a0, a1, ccw) {
      x4 = +x4, y5 = +y5, r3 = +r3, ccw = !!ccw;
      if (r3 < 0) throw new Error(`negative radius: ${r3}`);
      let dx = r3 * Math.cos(a0), dy = r3 * Math.sin(a0), x0 = x4 + dx, y0 = y5 + dy, cw = 1 ^ ccw, da = ccw ? a0 - a1 : a1 - a0;
      if (this._x1 === null) {
        this._append`M${x0},${y0}`;
      } else if (Math.abs(this._x1 - x0) > epsilon || Math.abs(this._y1 - y0) > epsilon) {
        this._append`L${x0},${y0}`;
      }
      if (!r3) return;
      if (da < 0) da = da % tau2 + tau2;
      if (da > tauEpsilon) {
        this._append`A${r3},${r3},0,1,${cw},${x4 - dx},${y5 - dy}A${r3},${r3},0,1,${cw},${this._x1 = x0},${this._y1 = y0}`;
      } else if (da > epsilon) {
        const x1 = x4 + r3 * Math.cos(a1);
        const y1 = y5 + r3 * Math.sin(a1);
        if (da >= pi2 && this._equal(x0, y0, x1, y1)) {
          da /= 2;
          let a00 = a0 + da;
          this._append`A${r3},${r3},0,${+(da >= pi2)},${cw},${x4 + r3 * Math.cos(a00)},${y5 + r3 * Math.sin(a00)}`;
        }
        this._append`A${r3},${r3},0,${+(da >= pi2)},${cw},${this._x1 = x1},${this._y1 = y1}`;
      }
    }
    rect(x4, y5, w2, h3) {
      this._append`M${this._x0 = this._x1 = +x4},${this._y0 = this._y1 = +y5}h${w2 = +w2}v${+h3}h${-w2}Z`;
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
  function constant6(x4) {
    return function constant7() {
      return x4;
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
    shape.digits = function(_3) {
      if (!arguments.length) return digits;
      if (_3 == null) {
        digits = null;
      } else {
        const d3 = Math.floor(_3);
        if (!(d3 >= 0)) throw new RangeError(`invalid digits: ${_3}`);
        digits = d3;
      }
      return shape;
    };
    return () => new Path(digits);
  }
  var slice2 = Array.prototype.slice;
  function array3(x4) {
    return typeof x4 === "object" && "length" in x4 ? x4 : Array.from(x4);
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
    point: function(x4, y5) {
      x4 = +x4, y5 = +y5;
      switch (this._point) {
        case 0:
          this._point = 1;
          this._line ? this._context.lineTo(x4, y5) : this._context.moveTo(x4, y5);
          break;
        case 1:
          this._point = 2;
        // falls through
        default:
          this._context.lineTo(x4, y5);
          break;
      }
    }
  };
  function curveLinear(context) {
    return new Linear(context);
  }
  function x3(p3) {
    return p3[0];
  }
  function y4(p3) {
    return p3[1];
  }
  function line(x$12, y$12) {
    var defined = constant6(true), context = null, curve = curveLinear, output = null, path2 = withPath(line2);
    x$12 = typeof x$12 === "function" ? x$12 : x$12 === void 0 ? x3 : constant6(x$12);
    y$12 = typeof y$12 === "function" ? y$12 : y$12 === void 0 ? y4 : constant6(y$12);
    function line2(data) {
      var i3, n2 = (data = array3(data)).length, d3, defined0 = false, buffer;
      if (context == null) output = curve(buffer = path2());
      for (i3 = 0; i3 <= n2; ++i3) {
        if (!(i3 < n2 && defined(d3 = data[i3], i3, data)) === defined0) {
          if (defined0 = !defined0) output.lineStart();
          else output.lineEnd();
        }
        if (defined0) output.point(+x$12(d3, i3, data), +y$12(d3, i3, data));
      }
      if (buffer) return output = null, buffer + "" || null;
    }
    line2.x = function(_3) {
      return arguments.length ? (x$12 = typeof _3 === "function" ? _3 : constant6(+_3), line2) : x$12;
    };
    line2.y = function(_3) {
      return arguments.length ? (y$12 = typeof _3 === "function" ? _3 : constant6(+_3), line2) : y$12;
    };
    line2.defined = function(_3) {
      return arguments.length ? (defined = typeof _3 === "function" ? _3 : constant6(!!_3), line2) : defined;
    };
    line2.curve = function(_3) {
      return arguments.length ? (curve = _3, context != null && (output = curve(context)), line2) : curve;
    };
    line2.context = function(_3) {
      return arguments.length ? (_3 == null ? context = output = null : output = curve(context = _3), line2) : context;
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
    point: function(a6, r3) {
      this._curve.point(r3 * Math.sin(a6), r3 * -Math.cos(a6));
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
  var s3 = sqrt(3) / 2;
  var k3 = 1 / sqrt(12);
  var a4 = (k3 / 2 + 1) * 3;
  function noop2() {
  }
  function point$3(that, x4, y5) {
    that._context.bezierCurveTo(
      (2 * that._x0 + that._x1) / 3,
      (2 * that._y0 + that._y1) / 3,
      (that._x0 + 2 * that._x1) / 3,
      (that._y0 + 2 * that._y1) / 3,
      (that._x0 + 4 * that._x1 + x4) / 6,
      (that._y0 + 4 * that._y1 + y5) / 6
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
    point: function(x4, y5) {
      x4 = +x4, y5 = +y5;
      switch (this._point) {
        case 0:
          this._point = 1;
          this._line ? this._context.lineTo(x4, y5) : this._context.moveTo(x4, y5);
          break;
        case 1:
          this._point = 2;
          break;
        case 2:
          this._point = 3;
          this._context.lineTo((5 * this._x0 + this._x1) / 6, (5 * this._y0 + this._y1) / 6);
        // falls through
        default:
          point$3(this, x4, y5);
          break;
      }
      this._x0 = this._x1, this._x1 = x4;
      this._y0 = this._y1, this._y1 = y5;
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
    point: function(x4, y5) {
      x4 = +x4, y5 = +y5;
      switch (this._point) {
        case 0:
          this._point = 1;
          this._x2 = x4, this._y2 = y5;
          break;
        case 1:
          this._point = 2;
          this._x3 = x4, this._y3 = y5;
          break;
        case 2:
          this._point = 3;
          this._x4 = x4, this._y4 = y5;
          this._context.moveTo((this._x0 + 4 * this._x1 + x4) / 6, (this._y0 + 4 * this._y1 + y5) / 6);
          break;
        default:
          point$3(this, x4, y5);
          break;
      }
      this._x0 = this._x1, this._x1 = x4;
      this._y0 = this._y1, this._y1 = y5;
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
    point: function(x4, y5) {
      x4 = +x4, y5 = +y5;
      switch (this._point) {
        case 0:
          this._point = 1;
          break;
        case 1:
          this._point = 2;
          break;
        case 2:
          this._point = 3;
          var x0 = (this._x0 + 4 * this._x1 + x4) / 6, y0 = (this._y0 + 4 * this._y1 + y5) / 6;
          this._line ? this._context.lineTo(x0, y0) : this._context.moveTo(x0, y0);
          break;
        case 3:
          this._point = 4;
        // falls through
        default:
          point$3(this, x4, y5);
          break;
      }
      this._x0 = this._x1, this._x1 = x4;
      this._y0 = this._y1, this._y1 = y5;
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
      var x4 = this._x, y5 = this._y, j2 = x4.length - 1;
      if (j2 > 0) {
        var x0 = x4[0], y0 = y5[0], dx = x4[j2] - x0, dy = y5[j2] - y0, i3 = -1, t5;
        while (++i3 <= j2) {
          t5 = i3 / j2;
          this._basis.point(
            this._beta * x4[i3] + (1 - this._beta) * (x0 + t5 * dx),
            this._beta * y5[i3] + (1 - this._beta) * (y0 + t5 * dy)
          );
        }
      }
      this._x = this._y = null;
      this._basis.lineEnd();
    },
    point: function(x4, y5) {
      this._x.push(+x4);
      this._y.push(+y5);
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
  function point$2(that, x4, y5) {
    that._context.bezierCurveTo(
      that._x1 + that._k * (that._x2 - that._x0),
      that._y1 + that._k * (that._y2 - that._y0),
      that._x2 + that._k * (that._x1 - x4),
      that._y2 + that._k * (that._y1 - y5),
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
    point: function(x4, y5) {
      x4 = +x4, y5 = +y5;
      switch (this._point) {
        case 0:
          this._point = 1;
          this._line ? this._context.lineTo(x4, y5) : this._context.moveTo(x4, y5);
          break;
        case 1:
          this._point = 2;
          this._x1 = x4, this._y1 = y5;
          break;
        case 2:
          this._point = 3;
        // falls through
        default:
          point$2(this, x4, y5);
          break;
      }
      this._x0 = this._x1, this._x1 = this._x2, this._x2 = x4;
      this._y0 = this._y1, this._y1 = this._y2, this._y2 = y5;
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
    point: function(x4, y5) {
      x4 = +x4, y5 = +y5;
      switch (this._point) {
        case 0:
          this._point = 1;
          this._x3 = x4, this._y3 = y5;
          break;
        case 1:
          this._point = 2;
          this._context.moveTo(this._x4 = x4, this._y4 = y5);
          break;
        case 2:
          this._point = 3;
          this._x5 = x4, this._y5 = y5;
          break;
        default:
          point$2(this, x4, y5);
          break;
      }
      this._x0 = this._x1, this._x1 = this._x2, this._x2 = x4;
      this._y0 = this._y1, this._y1 = this._y2, this._y2 = y5;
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
    point: function(x4, y5) {
      x4 = +x4, y5 = +y5;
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
          point$2(this, x4, y5);
          break;
      }
      this._x0 = this._x1, this._x1 = this._x2, this._x2 = x4;
      this._y0 = this._y1, this._y1 = this._y2, this._y2 = y5;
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
  function point$1(that, x4, y5) {
    var x1 = that._x1, y1 = that._y1, x22 = that._x2, y22 = that._y2;
    if (that._l01_a > epsilon3) {
      var a6 = 2 * that._l01_2a + 3 * that._l01_a * that._l12_a + that._l12_2a, n2 = 3 * that._l01_a * (that._l01_a + that._l12_a);
      x1 = (x1 * a6 - that._x0 * that._l12_2a + that._x2 * that._l01_2a) / n2;
      y1 = (y1 * a6 - that._y0 * that._l12_2a + that._y2 * that._l01_2a) / n2;
    }
    if (that._l23_a > epsilon3) {
      var b = 2 * that._l23_2a + 3 * that._l23_a * that._l12_a + that._l12_2a, m4 = 3 * that._l23_a * (that._l23_a + that._l12_a);
      x22 = (x22 * b + that._x1 * that._l23_2a - x4 * that._l12_2a) / m4;
      y22 = (y22 * b + that._y1 * that._l23_2a - y5 * that._l12_2a) / m4;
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
    point: function(x4, y5) {
      x4 = +x4, y5 = +y5;
      if (this._point) {
        var x23 = this._x2 - x4, y23 = this._y2 - y5;
        this._l23_a = Math.sqrt(this._l23_2a = Math.pow(x23 * x23 + y23 * y23, this._alpha));
      }
      switch (this._point) {
        case 0:
          this._point = 1;
          this._line ? this._context.lineTo(x4, y5) : this._context.moveTo(x4, y5);
          break;
        case 1:
          this._point = 2;
          break;
        case 2:
          this._point = 3;
        // falls through
        default:
          point$1(this, x4, y5);
          break;
      }
      this._l01_a = this._l12_a, this._l12_a = this._l23_a;
      this._l01_2a = this._l12_2a, this._l12_2a = this._l23_2a;
      this._x0 = this._x1, this._x1 = this._x2, this._x2 = x4;
      this._y0 = this._y1, this._y1 = this._y2, this._y2 = y5;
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
    point: function(x4, y5) {
      x4 = +x4, y5 = +y5;
      if (this._point) {
        var x23 = this._x2 - x4, y23 = this._y2 - y5;
        this._l23_a = Math.sqrt(this._l23_2a = Math.pow(x23 * x23 + y23 * y23, this._alpha));
      }
      switch (this._point) {
        case 0:
          this._point = 1;
          this._x3 = x4, this._y3 = y5;
          break;
        case 1:
          this._point = 2;
          this._context.moveTo(this._x4 = x4, this._y4 = y5);
          break;
        case 2:
          this._point = 3;
          this._x5 = x4, this._y5 = y5;
          break;
        default:
          point$1(this, x4, y5);
          break;
      }
      this._l01_a = this._l12_a, this._l12_a = this._l23_a;
      this._l01_2a = this._l12_2a, this._l12_2a = this._l23_2a;
      this._x0 = this._x1, this._x1 = this._x2, this._x2 = x4;
      this._y0 = this._y1, this._y1 = this._y2, this._y2 = y5;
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
    point: function(x4, y5) {
      x4 = +x4, y5 = +y5;
      if (this._point) {
        var x23 = this._x2 - x4, y23 = this._y2 - y5;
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
          point$1(this, x4, y5);
          break;
      }
      this._l01_a = this._l12_a, this._l12_a = this._l23_a;
      this._l01_2a = this._l12_2a, this._l12_2a = this._l23_2a;
      this._x0 = this._x1, this._x1 = this._x2, this._x2 = x4;
      this._y0 = this._y1, this._y1 = this._y2, this._y2 = y5;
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
    point: function(x4, y5) {
      x4 = +x4, y5 = +y5;
      if (this._point) this._context.lineTo(x4, y5);
      else this._point = 1, this._context.moveTo(x4, y5);
    }
  };
  function sign(x4) {
    return x4 < 0 ? -1 : 1;
  }
  function slope3(that, x22, y22) {
    var h0 = that._x1 - that._x0, h1 = x22 - that._x1, s0 = (that._y1 - that._y0) / (h0 || h1 < 0 && -0), s1 = (y22 - that._y1) / (h1 || h0 < 0 && -0), p3 = (s0 * h1 + s1 * h0) / (h0 + h1);
    return (sign(s0) + sign(s1)) * Math.min(Math.abs(s0), Math.abs(s1), 0.5 * Math.abs(p3)) || 0;
  }
  function slope2(that, t5) {
    var h3 = that._x1 - that._x0;
    return h3 ? (3 * (that._y1 - that._y0) / h3 - t5) / 2 : t5;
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
    point: function(x4, y5) {
      var t12 = NaN;
      x4 = +x4, y5 = +y5;
      if (x4 === this._x1 && y5 === this._y1) return;
      switch (this._point) {
        case 0:
          this._point = 1;
          this._line ? this._context.lineTo(x4, y5) : this._context.moveTo(x4, y5);
          break;
        case 1:
          this._point = 2;
          break;
        case 2:
          this._point = 3;
          point(this, slope2(this, t12 = slope3(this, x4, y5)), t12);
          break;
        default:
          point(this, this._t0, t12 = slope3(this, x4, y5));
          break;
      }
      this._x0 = this._x1, this._x1 = x4;
      this._y0 = this._y1, this._y1 = y5;
      this._t0 = t12;
    }
  };
  function MonotoneY(context) {
    this._context = new ReflectContext(context);
  }
  (MonotoneY.prototype = Object.create(MonotoneX.prototype)).point = function(x4, y5) {
    MonotoneX.prototype.point.call(this, y5, x4);
  };
  function ReflectContext(context) {
    this._context = context;
  }
  ReflectContext.prototype = {
    moveTo: function(x4, y5) {
      this._context.moveTo(y5, x4);
    },
    closePath: function() {
      this._context.closePath();
    },
    lineTo: function(x4, y5) {
      this._context.lineTo(y5, x4);
    },
    bezierCurveTo: function(x1, y1, x22, y22, x4, y5) {
      this._context.bezierCurveTo(y1, x1, y22, x22, y5, x4);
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
      var x4 = this._x, y5 = this._y, n2 = x4.length;
      if (n2) {
        this._line ? this._context.lineTo(x4[0], y5[0]) : this._context.moveTo(x4[0], y5[0]);
        if (n2 === 2) {
          this._context.lineTo(x4[1], y5[1]);
        } else {
          var px = controlPoints(x4), py = controlPoints(y5);
          for (var i0 = 0, i1 = 1; i1 < n2; ++i0, ++i1) {
            this._context.bezierCurveTo(px[0][i0], py[0][i0], px[1][i0], py[1][i0], x4[i1], y5[i1]);
          }
        }
      }
      if (this._line || this._line !== 0 && n2 === 1) this._context.closePath();
      this._line = 1 - this._line;
      this._x = this._y = null;
    },
    point: function(x4, y5) {
      this._x.push(+x4);
      this._y.push(+y5);
    }
  };
  function controlPoints(x4) {
    var i3, n2 = x4.length - 1, m4, a6 = new Array(n2), b = new Array(n2), r3 = new Array(n2);
    a6[0] = 0, b[0] = 2, r3[0] = x4[0] + 2 * x4[1];
    for (i3 = 1; i3 < n2 - 1; ++i3) a6[i3] = 1, b[i3] = 4, r3[i3] = 4 * x4[i3] + 2 * x4[i3 + 1];
    a6[n2 - 1] = 2, b[n2 - 1] = 7, r3[n2 - 1] = 8 * x4[n2 - 1] + x4[n2];
    for (i3 = 1; i3 < n2; ++i3) m4 = a6[i3] / b[i3 - 1], b[i3] -= m4, r3[i3] -= m4 * r3[i3 - 1];
    a6[n2 - 1] = r3[n2 - 1] / b[n2 - 1];
    for (i3 = n2 - 2; i3 >= 0; --i3) a6[i3] = (r3[i3] - a6[i3 + 1]) / b[i3];
    b[n2 - 1] = (x4[n2] + a6[n2 - 1]) / 2;
    for (i3 = 0; i3 < n2 - 1; ++i3) b[i3] = 2 * x4[i3 + 1] - a6[i3 + 1];
    return [a6, b];
  }
  function Step(context, t5) {
    this._context = context;
    this._t = t5;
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
    point: function(x4, y5) {
      x4 = +x4, y5 = +y5;
      switch (this._point) {
        case 0:
          this._point = 1;
          this._line ? this._context.lineTo(x4, y5) : this._context.moveTo(x4, y5);
          break;
        case 1:
          this._point = 2;
        // falls through
        default: {
          if (this._t <= 0) {
            this._context.lineTo(this._x, y5);
            this._context.lineTo(x4, y5);
          } else {
            var x1 = this._x * (1 - this._t) + x4 * this._t;
            this._context.lineTo(x1, this._y);
            this._context.lineTo(x1, y5);
          }
          break;
        }
      }
      this._x = x4, this._y = y5;
    }
  };

  // frontend/src/usage-trend.ts
  var SPARK_W = 120;
  var SPARK_H = 24;
  function renderUsageTrend(d3) {
    const series = d3.series || [];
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
      const x4 = linear2().domain([0, Math.max(values.length - 1, 1)]).range([1, SPARK_W - 1]);
      const y5 = linear2().domain([0, Math.max(...values, 1)]).range([SPARK_H - 2, 2]);
      const line2 = line().x((_3, i3) => x4(i3)).y((v3) => y5(v3));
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

  // node_modules/.pnpm/preact@11.2.0/node_modules/preact/jsx-runtime/dist/jsxRuntime.mjs
  var f3 = /* @__PURE__ */ Symbol.for("pv");
  var o3 = 0;
  function a5(t5, e3, n2, u3, a6, i3) {
    e3 || (e3 = {});
    var c4, l3, p3 = e3;
    if ("ref" in p3 && "function" != typeof t5) for (l3 in p3 = {}, e3) "ref" == l3 ? c4 = e3[l3] : p3[l3] = e3[l3];
    var s4 = { type: t5, props: p3, key: n2, ref: c4, __k: null, __: null, __b: 0, __e: null, __c: null, constructor: f3, __v: --o3, __i: -1, __u: 0 };
    return (a6 || i3) && (s4.__source = a6, s4.__self = i3), n.vnode && n.vnode(s4), s4;
  }

  // frontend/src/Card.tsx
  function Card({ id: id2, head, onExpand, children: children2 }) {
    const [collapsed, setCollapsed] = d2(true);
    const toggle = () => {
      setCollapsed(!collapsed);
      if (collapsed) onExpand();
    };
    return /* @__PURE__ */ a5("div", { id: id2, class: collapsed ? "card collapsed" : "card", children: [
      /* @__PURE__ */ a5(
        "div",
        {
          id: `${id2}-head`,
          class: "card-head",
          role: "button",
          tabIndex: 0,
          "aria-expanded": !collapsed,
          onClick: toggle,
          onKeyDown: (e3) => {
            if (e3.key === "Enter" || e3.key === " ") {
              e3.preventDefault();
              toggle();
            }
          },
          children: [
            /* @__PURE__ */ a5("span", { class: "caret", children: "▸" }),
            head
          ]
        }
      ),
      /* @__PURE__ */ a5("div", { id: `${id2}-body` }),
      children2
    ] });
  }
  function AgentCards() {
    return /* @__PURE__ */ a5($, { children: [
      /* @__PURE__ */ a5(
        Card,
        {
          id: "usage-trend",
          onExpand: fetchUsageTrend,
          head: /* @__PURE__ */ a5($, { children: [
            /* @__PURE__ */ a5("span", { class: "title", children: "call metrics" }),
            /* @__PURE__ */ a5("span", { class: "total", id: "usage-trend-total" })
          ] })
        }
      ),
      /* @__PURE__ */ a5(
        Card,
        {
          id: "eval",
          onExpand: fetchEval,
          head: /* @__PURE__ */ a5($, { children: [
            /* @__PURE__ */ a5("span", { class: "title", children: "retrieval quality" }),
            /* @__PURE__ */ a5("span", { class: "qc", id: "eval-qc" })
          ] })
        }
      ),
      /* @__PURE__ */ a5(
        Card,
        {
          id: "dream",
          onExpand: fetchDream,
          head: /* @__PURE__ */ a5($, { children: [
            /* @__PURE__ */ a5("span", { class: "pill", children: [
              /* @__PURE__ */ a5("span", { class: "dot" }),
              /* @__PURE__ */ a5("span", { id: "dream-state", children: "dream" })
            ] }),
            /* @__PURE__ */ a5("span", { class: "idle", id: "dream-idle" })
          ] }),
          children: /* @__PURE__ */ a5("div", { id: "dream-actions", children: [
            /* @__PURE__ */ a5("button", { id: "dream-run-light", "data-tier": "light", children: "Run light" }),
            /* @__PURE__ */ a5("button", { id: "dream-run-heavy", "data-tier": "heavy", children: "Run heavy" }),
            /* @__PURE__ */ a5("span", { id: "dream-action-msg" })
          ] })
        }
      )
    ] });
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

  // frontend/src/activity.ts
  var tally = { read: 0, create: 0, update: 0, delete: 0 };
  function renderTally() {
    document.getElementById("activity-tally").innerHTML = Object.entries(tally).map(([k4, n2]) => `<span><i style="background:${KIND_COLOURS[k4]}"></i>${n2}</span>`).join("");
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
      if (shouldRefetchGraph(data.events)) hooks2.onWrite();
      for (const ev of data.events) {
        tally[ev.kind] = (tally[ev.kind] || 0) + 1;
        for (const name of ev.entities) hooks2.onEntity(name, ev);
        addToFeed(ev);
      }
      hooks2.onEvents(data.events);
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
  var hooks2;
  function initActivity(activityHooks) {
    hooks2 = activityHooks;
    renderTally();
    primeActivity();
  }

  // frontend/src/ego.ts
  var LAYOUT_TICKS = 200;
  var CENTRE_RADIUS = 10;
  var NODE_RADIUS = 6;
  var LABEL_MAX_CHARS = 28;
  function renderEgo({ svg: svg2, caption, entity, relations, entities, hops, onSelect }) {
    const { nodes: names, links: links2, truncated } = egoGraph(relations, entity.project, entity.name, hops);
    const byName = new Map(entities.filter((e3) => e3.project === entity.project).map((e3) => [e3.name, e3]));
    const width2 = svg2.clientWidth || 420, height2 = svg2.clientHeight || 260;
    const nodes2 = names.map((name, i3) => ({ name, entity: byName.get(name), centre: i3 === 0, ...i3 === 0 ? { fx: 0, fy: 0 } : {} }));
    const edges = links2.map((l3) => ({ source: l3.source, target: l3.target, type: l3.relation_type }));
    simulation(nodes2).force("link", link(edges).id((d3) => d3.name).distance(90)).force("charge", manyBody().strength(-220)).force("collide", collide(30)).stop().tick(LAYOUT_TICKS);
    const xs = nodes2.map((d3) => d3.x), ys = nodes2.map((d3) => d3.y), pad = 40;
    const minX = Math.min(...xs) - pad, minY = Math.min(...ys) - pad;
    const viewW = Math.max(Math.max(...xs) + pad - minX, width2 / 2), viewH = Math.max(Math.max(...ys) + pad - minY, height2 / 2);
    const root2 = select(svg2).attr("viewBox", `${minX} ${minY} ${viewW} ${viewH}`);
    root2.selectAll("*").remove();
    root2.append("g").selectAll("line").data(edges).join("line").attr("class", "link").attr("x1", (d3) => d3.source.x).attr("y1", (d3) => d3.source.y).attr("x2", (d3) => d3.target.x).attr("y2", (d3) => d3.target.y).append("title").text((d3) => `${d3.source.name} ${d3.type} ${d3.target.name}`);
    const node = root2.append("g").selectAll("g").data(nodes2).join("g").attr("class", (d3) => "node" + (d3.centre ? " centre" : "")).attr("transform", (d3) => `translate(${d3.x},${d3.y})`).attr("tabindex", (d3) => d3.centre ? null : 0).attr("role", (d3) => d3.centre ? null : "link").attr("aria-label", (d3) => d3.name).style("cursor", (d3) => d3.centre ? "default" : "pointer").on("click", (_e, d3) => {
      if (!d3.centre) onSelect(d3.name);
    }).on("keydown", (e3, d3) => {
      if (!d3.centre && (e3.key === "Enter" || e3.key === " ")) {
        e3.preventDefault();
        onSelect(d3.name);
      }
    });
    node.append("circle").attr("r", (d3) => d3.centre ? CENTRE_RADIUS : NODE_RADIUS).attr("fill", (d3) => TYPE_COLOURS[d3.entity?.entity_type] || fallbackColour).style("stroke", (d3) => d3.centre ? null : statusColours[d3.entity?.status] || null);
    node.append("text").attr("dy", (d3) => (d3.centre ? CENTRE_RADIUS : NODE_RADIUS) + 12).attr("text-anchor", "middle").text((d3) => d3.name.length > LABEL_MAX_CHARS ? d3.name.slice(0, LABEL_MAX_CHARS - 1) + "…" : d3.name);
    node.append("title").text((d3) => [d3.name, d3.entity?.entity_type, d3.entity?.status].filter(Boolean).join(" · "));
    const others = names.length - 1;
    caption.textContent = others ? `${others} neighbour${others === 1 ? "" : "s"} within ${hops} hop${hops === 1 ? "" : "s"}` + (truncated ? " (nearest shown)" : "") : "No relations yet";
  }

  // frontend/src/DetailPanel.tsx
  var scoreColour = (score) => score > 0 ? "#3fb950" : score < 0 ? "#f85149" : "#8b949e";
  var signed = (score) => score > 0 ? `+${score}` : `${score}`;
  var localTime = (sqlTime) => (/* @__PURE__ */ new Date(sqlTime + "Z")).toLocaleString();
  function created(d3) {
    if (!d3.created_at) return "";
    return `Created: ${localTime(d3.created_at)}` + (d3.updated_at && d3.updated_at !== d3.created_at ? ` | Updated: ${localTime(d3.updated_at)}` : "");
  }
  function DetailPanel(props) {
    const { entity: d3, voteSize: voteSize2, mergeSource: mergeSource2, routeTo: routeTo2 } = props;
    const [busy, setBusy] = d2(/* @__PURE__ */ new Set());
    const run = async (key, action) => {
      setBusy((b) => new Set(b).add(key));
      try {
        await action();
      } finally {
        setBusy((b) => {
          const next = new Set(b);
          next.delete(key);
          return next;
        });
      }
    };
    const link2 = (project, name) => /* @__PURE__ */ a5("a", { href: routeTo2(project, name), children: name || project });
    const score = d3.vote_score || 0;
    return /* @__PURE__ */ a5($, { children: [
      /* @__PURE__ */ a5("button", { id: "panel-close", "aria-label": "Close entity", onClick: props.onClose, children: "×" }),
      /* @__PURE__ */ a5("h2", { id: "p-name", children: d3.name }),
      /* @__PURE__ */ a5("h3", { id: "p-type", children: d3.entity_type }),
      /* @__PURE__ */ a5("div", { id: "p-status", children: d3.status && /* @__PURE__ */ a5("span", { class: "status-badge", style: { border: `1px solid ${statusColours[d3.status] || "#30363d"}` }, children: d3.status }) }),
      /* @__PURE__ */ a5("div", { id: "p-created", children: created(d3) }),
      /* @__PURE__ */ a5("figure", { id: "ego-box", children: [
        /* @__PURE__ */ a5("svg", { id: "ego", role: "group", "aria-label": "Neighbours graph" }),
        /* @__PURE__ */ a5("figcaption", { children: [
          /* @__PURE__ */ a5("span", { id: "ego-caption" }),
          /* @__PURE__ */ a5("span", { id: "ego-hops", class: "chips", role: "group", "aria-label": "Neighbour depth", children: [1, 2].map((hops) => /* @__PURE__ */ a5("button", { class: "chip", "data-hops": hops, "aria-pressed": hops === props.egoHops, onClick: () => props.onHops(hops), children: [
            hops,
            " hop",
            hops > 1 ? "s" : ""
          ] })) })
        ] })
      ] }),
      /* @__PURE__ */ a5("div", { id: "p-votes", children: [
        "Votes: ",
        /* @__PURE__ */ a5("span", { style: { color: scoreColour(score) }, children: signed(score) })
      ] }),
      /* @__PURE__ */ a5("div", { id: "p-vote-buttons", children: [
        /* @__PURE__ */ a5("button", { id: "vote-up", disabled: busy.has(""), onClick: () => run("", () => props.onVote(voteSize2)), children: [
          "+",
          voteSize2
        ] }),
        /* @__PURE__ */ a5("button", { id: "vote-down", disabled: busy.has(""), onClick: () => run("", () => props.onVote(-voteSize2)), children: [
          "-",
          voteSize2
        ] }),
        /* @__PURE__ */ a5("label", { children: [
          "size ",
          /* @__PURE__ */ a5("select", { id: "vote-size", value: voteSize2, onChange: (e3) => props.onVoteSize(Number(e3.currentTarget.value)), children: Array.from({ length: props.maxVoteSize }, (_3, i3) => /* @__PURE__ */ a5("option", { value: i3 + 1, children: i3 + 1 })) })
        ] })
      ] }),
      /* @__PURE__ */ a5("div", { id: "p-project", children: [
        "in ",
        link2(d3.project, "")
      ] }),
      /* @__PURE__ */ a5("div", { id: "p-relations", children: props.relations.map((g4) => /* @__PURE__ */ a5($, { children: [
        /* @__PURE__ */ a5("h4", { children: [
          g4.type,
          " (",
          g4.direction === "out" ? "to" : "from",
          ")"
        ] }),
        g4.names.map((n2) => link2(n2.project, n2.name))
      ] })) }),
      /* @__PURE__ */ a5("details", { id: "p-paths", hidden: !props.paths.length, children: [
        /* @__PURE__ */ a5("summary", { children: [
          "On disk (",
          props.paths.length,
          ")"
        ] }),
        props.paths.map((p3) => /* @__PURE__ */ a5("div", { class: "path", children: p3 }))
      ] }),
      /* @__PURE__ */ a5("h4", { class: "obs-head", children: "Observations" }),
      /* @__PURE__ */ a5("div", { id: "p-obs", children: (d3.observations || []).map((o4) => {
        const hash = o4.content_hash, obsScore = o4.vote_score || 0, armed = hash === mergeSource2, disabled = busy.has(hash);
        const merge = armed ? /* @__PURE__ */ a5("button", { class: "obs-btn obs-merge-btn armed", onClick: () => props.onArmMerge(null), children: "cancel" }) : mergeSource2 ? /* @__PURE__ */ a5("button", { class: "obs-btn obs-merge-btn", disabled, onClick: () => run(hash, () => props.onMerge(hash)), children: "merge into" }) : /* @__PURE__ */ a5("button", { class: "obs-btn obs-merge-btn", onClick: () => props.onArmMerge(hash), children: "merge" });
        return /* @__PURE__ */ a5("div", { class: armed ? "obs armed" : "obs", children: [
          /* @__PURE__ */ a5("span", { class: "obs-meta", children: [
            /* @__PURE__ */ a5("span", { class: "obs-hash", children: hash }),
            o4.provenance && /* @__PURE__ */ a5("span", { class: `obs-from ${o4.provenance}`, children: o4.provenance }),
            /* @__PURE__ */ a5("span", { class: "obs-date", children: o4.created_at ? localTime(o4.created_at) : "" }),
            /* @__PURE__ */ a5("span", { class: "obs-vote", children: [
              /* @__PURE__ */ a5("span", { class: "obs-score", style: { color: scoreColour(obsScore) }, children: signed(obsScore) }),
              /* @__PURE__ */ a5("button", { class: "obs-btn", disabled, onClick: () => run(hash, () => props.onObservationVote(hash, voteSize2)), children: [
                "+",
                voteSize2
              ] }),
              /* @__PURE__ */ a5("button", { class: "obs-btn", disabled, onClick: () => run(hash, () => props.onObservationVote(hash, -voteSize2)), children: [
                "-",
                voteSize2
              ] }),
              merge
            ] })
          ] }),
          /* @__PURE__ */ a5("span", { class: "obs-text", children: o4.content })
        ] }, hash);
      }) })
    ] });
  }

  // frontend/src/Facets.tsx
  function Chips({ id: id2, label, entries, isPressed, onPick }) {
    return /* @__PURE__ */ a5("div", { id: id2, class: "chips", role: "group", "aria-label": label, children: entries.map(([value2, count]) => /* @__PURE__ */ a5("button", { class: "chip", "data-value": value2, "aria-pressed": isPressed(value2), onClick: () => onPick(value2), children: [
      value2,
      " ",
      /* @__PURE__ */ a5("span", { class: "n", children: count })
    ] }, value2)) });
  }
  function Facets(props) {
    const { pressed, onToggle } = props;
    const anyPressed = Object.values(pressed).some((values) => values.size > 0);
    return /* @__PURE__ */ a5($, { children: [
      /* @__PURE__ */ a5("h2", { children: "Project" }),
      /* @__PURE__ */ a5(Chips, { id: "project-chips", label: "Project", entries: props.projects, isPressed: (v3) => v3 === props.shownProject, onPick: props.onProject }),
      /* @__PURE__ */ a5("h2", { children: "Type" }),
      /* @__PURE__ */ a5(Chips, { id: "type-chips", label: "Entity type", entries: props.types, isPressed: (v3) => pressed.type.has(v3), onPick: (v3) => onToggle("type", v3) }),
      /* @__PURE__ */ a5("h2", { children: "Status" }),
      /* @__PURE__ */ a5(Chips, { id: "status-chips", label: "Status", entries: props.statuses, isPressed: (v3) => pressed.status.has(v3), onPick: (v3) => onToggle("status", v3) }),
      /* @__PURE__ */ a5("div", { id: "provenance-facet", hidden: !props.provenances, children: [
        /* @__PURE__ */ a5("h2", { children: "Provenance" }),
        /* @__PURE__ */ a5(Chips, { id: "provenance-chips", label: "Provenance", entries: props.provenances || [], isPressed: (v3) => pressed.provenance.has(v3), onPick: (v3) => onToggle("provenance", v3) })
      ] }),
      /* @__PURE__ */ a5("button", { id: "clear-facets", hidden: !props.shownProject && !anyPressed, onClick: props.onClear, children: "Clear filters" })
    ] });
  }

  // frontend/src/Results.tsx
  var rowKey = (h3) => `${h3.project}\0${h3.name}`;
  function Results({ rows, limit, summary, empty: empty2, searching, selected, onOpen, onMore }) {
    const [activeKey, setActiveKey] = d2(null);
    const shown = rows.slice(0, limit), selectedIndex = shown.findIndex((h3) => h3.project === selected.project && h3.name === selected.name);
    const activeIndex = shown.findIndex((h3) => rowKey(h3) === activeKey);
    const tabbable = activeIndex >= 0 ? activeIndex : Math.max(selectedIndex, 0);
    return /* @__PURE__ */ a5($, { children: [
      /* @__PURE__ */ a5("div", { id: "list-summary", "aria-live": "polite", children: summary }),
      /* @__PURE__ */ a5("ul", { id: "entity-list", role: "listbox", "aria-label": "Entities", children: shown.map((h3, i3) => {
        const snip = searching && h3.observations && h3.observations[0];
        return /* @__PURE__ */ a5(
          "li",
          {
            role: "option",
            tabIndex: i3 === tabbable ? 0 : -1,
            "aria-selected": i3 === selectedIndex,
            "data-project": h3.project,
            "data-name": h3.name,
            onFocus: () => setActiveKey(rowKey(h3)),
            onClick: () => onOpen(h3.project, h3.name),
            children: [
              h3.rank ? /* @__PURE__ */ a5("span", { class: "rank", children: h3.rank }) : null,
              /* @__PURE__ */ a5("span", { class: "nm", children: h3.name }),
              /* @__PURE__ */ a5("span", { class: "sub", children: [h3.entity_type, h3.project, h3.status].filter(Boolean).join(" · ") }),
              snip && /* @__PURE__ */ a5("span", { class: "snip", children: snip.content })
            ]
          },
          rowKey(h3)
        );
      }) }),
      /* @__PURE__ */ a5("p", { id: "list-empty", hidden: rows.length > 0, children: empty2 }),
      /* @__PURE__ */ a5("button", { id: "show-more", hidden: rows.length <= limit, onClick: onMore, children: [
        "Show more (",
        rows.length - limit,
        " left)"
      ] })
    ] });
  }

  // frontend/src/main.ts
  var CONFIG = JSON.parse(document.getElementById("vis-config").textContent);
  var MAX_VOTE_MAGNITUDE = CONFIG.maxVoteMagnitude;
  var svg = select("#map");
  var width = () => svg.node().clientWidth || window.innerWidth;
  var height = () => svg.node().clientHeight || window.innerHeight;
  var g3 = svg.append("g");
  var linkLayer = g3.append("g");
  var labelLayer = g3.append("g");
  var nodeLayer = g3.append("g");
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
  var touchesSelection = (l3) => l3.source.id === selectedNode || l3.target.id === selectedNode;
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
  var nodeClass = (d3) => "node" + (orphans.has(d3.id) ? " orphan" : "") + (d3.id === selectedNode ? " selected" : "") + (d3.entity_type === "project" ? " project-node" : "") + (labelledIds.has(d3.id) ? " labelled" : "");
  var nodeAt = (x4, y5) => {
    if (!simulation2) return null;
    const slack = HIT_SLACK_PX / viewTransform.k, d3 = simulation2.find(x4, y5, NODE_RADIUS_MAX + slack);
    return d3 && Math.hypot(d3.x - x4, d3.y - y5) <= nodeRadius(d3) + slack ? d3 : null;
  };
  var nodeUnder = (e3) => nodeAt(...pointer(e3.changedTouches ? e3.changedTouches[0] : e3, g3.node()));
  var onNodeGestureStart = (e3) => (e3.type === "mousedown" || e3.type === "touchstart") && nodeUnder(e3);
  var zoom3 = zoom2().scaleExtent([zoomMin, ZOOM_MAX]).filter((e3) => !e3.button && (!e3.ctrlKey || e3.type === "wheel") && !onNodeGestureStart(e3)).on("zoom", (e3) => {
    viewTransform = e3.transform;
    g3.attr("transform", e3.transform);
    updateLinkPx();
    if (canvasMode) drawCanvas();
    else updateSvgLabels();
    if (e3.sourceEvent) {
      lastUserInteract = Date.now();
      refitView = false;
    }
  });
  svg.call(zoom3);
  updateLinkPx();
  function updateZoomExtent() {
    const placed = nodes.filter((d3) => Number.isFinite(d3.x) && Number.isFinite(d3.y));
    if (!placed.length) return;
    if (simulation2 && simulation2.alpha() > simulation2.alphaMin()) zoomMin = ZOOM_FLOOR;
    else {
      const xs = placed.map((d3) => d3.x), ys = placed.map((d3) => d3.y), pad = 2 * (Math.max(...placed.map(nodeRadius)) + 40);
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
  var connectedIds = (relations) => new Set(relations.flatMap((r3) => [nodeKey(r3.project, r3.source), nodeKey(targetProject(r3), r3.target)]));
  var mapView = false;
  var routeTo = (project, name = "") => formatRoute({ project, name, map: mapView });
  async function castVote(vote) {
    if (!panelDatum) return;
    const d3 = panelDatum, { project, name } = d3;
    try {
      const { ok, body: data } = await postJson("/api/vote", { project, name, vote });
      if (!ok) return;
      d3.vote_score = data.vote_score;
      const live = nodes.find((n2) => n2.id === nodeKey(project, name));
      if (live) live.vote_score = data.vote_score;
      if (panelDatum === d3) renderDetail();
    } catch {
    }
  }
  var voteSize = 1;
  var touchObservations = (d3) => d3.obsVersion = (d3.obsVersion || 0) + 1;
  async function castObservationVote(hash, vote) {
    if (!panelDatum) return;
    const d3 = panelDatum, { project, name } = d3;
    try {
      const { ok, body: data } = await postJson("/api/vote-observation", { project, name, observationHash: hash, vote });
      if (!ok) return;
      touchObservations(d3);
      (d3.observations || []).forEach((o4) => {
        if (o4.content_hash === hash) o4.vote_score = data.vote_score;
      });
      if (panelDatum === d3) renderDetail();
    } catch {
    }
  }
  async function castObservationMerge(targetHash) {
    if (!panelDatum || !mergeSource) return;
    const d3 = panelDatum, { project, name } = d3;
    const sourceHash = mergeSource;
    try {
      const { ok } = await postJson("/api/merge-observation", { project, name, sourceHash, targetHash });
      if (!ok) return;
      touchObservations(d3);
      d3.observations = (d3.observations || []).filter((o4) => o4.content_hash !== sourceHash);
      if (panelDatum === d3) {
        mergeSource = null;
        renderDetail();
      }
    } catch {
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
    list.replaceChildren(...projects.map((p3) => Object.assign(document.createElement("option"), { value: p3 })));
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
    } catch (e3) {
      document.getElementById("status").textContent = "error: " + e3.message;
    }
  }
  function showGraph() {
    const project = shownProject;
    const data = project ? { entities: currentData.entities.filter((e3) => e3.project === project), relations: currentData.relations.filter((r3) => r3.project === project && targetProject(r3) === project) } : currentData;
    document.getElementById("status").textContent = `${data.entities.length} nodes, ${data.relations.length} edges`;
    const connected = connectedIds(data.relations);
    const orphanCount = data.entities.filter((e3) => !connected.has(nodeKey(e3.project, e3.name)) && e3.entity_type !== "project").length;
    if (orphanCount) document.getElementById("status").textContent += `, ${orphanCount} orphan${orphanCount > 1 ? "s" : ""}`;
    const demotedCount = data.entities.filter((e3) => (e3.vote_score || 0) < 0).length;
    if (demotedCount) document.getElementById("status").textContent += `, ${demotedCount} demoted`;
    if (mapView) render(data);
  }
  var nodeRadius = (d3) => 5 + Math.min((relCount.get(d3.id) || 0) * 2, NODE_RADIUS_MAX - 5);
  function forceCollideApart(componentGap) {
    let nodes2, radius, radii = new Float64Array(0), push = new Float64Array(0), size = new Float64Array(0);
    const prepare = (q2) => {
      q2.r = q2.data ? radii[q2.data.index] : 0;
      for (let i3 = 0; i3 < 4; ++i3) if (q2[i3] && q2[i3].r > q2.r) q2.r = q2[i3].r;
    };
    function force() {
      const gap = simulation2.alphaTarget() ? 0 : componentGap;
      radii = Float64Array.from(nodes2, radius);
      const tree = quadtree(nodes2, (d3) => d3.x + d3.vx, (d3) => d3.y + d3.vy).visitAfter(prepare);
      push.fill(0);
      for (const node of nodes2) {
        const ri = radii[node.index], xi = node.x + node.vx, yi = node.y + node.vy;
        tree.visit((q2, x0, y0, x1, y1) => {
          const r3 = ri + q2.r + gap;
          if (!q2.data) return x0 > xi + r3 || x1 < xi - r3 || y0 > yi + r3 || y1 < yi - r3;
          for (let d3 = q2; d3; d3 = d3.next) {
            const other = d3.data;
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
    force.initialize = (n2) => {
      nodes2 = n2;
    };
    force.radius = (f4) => (radius = f4, force);
    force.components = (ns, ls) => {
      const index2 = new Map(ns.map((d3, i3) => [d3.id, i3])), parent = ns.map((_3, i3) => i3);
      const root2 = (i3) => {
        while (parent[i3] !== i3) i3 = parent[i3] = parent[parent[i3]];
        return i3;
      };
      ls.forEach((l3) => {
        parent[root2(index2.get(l3.source.id ?? l3.source))] = root2(index2.get(l3.target.id ?? l3.target));
      });
      const ids = /* @__PURE__ */ new Map();
      ns.forEach((d3, i3) => {
        const r3 = root2(i3);
        if (!ids.has(r3)) ids.set(r3, ids.size);
        d3.component = ids.get(r3);
      });
      size = new Float64Array(ids.size);
      for (const d3 of ns) size[d3.component]++;
      push = new Float64Array(2 * ids.size);
      return force;
    };
    return force;
  }
  function render(data) {
    const incoming = data.entities.map((e3) => ({ ...e3, id: nodeKey(e3.project, e3.name) }));
    const nodeSet = new Set(incoming.map((n2) => n2.id));
    const newLinks = data.relations.map((r3) => ({ source: nodeKey(r3.project, r3.source), target: nodeKey(targetProject(r3), r3.target), type: r3.relation_type })).filter((l3) => nodeSet.has(l3.source) && nodeSet.has(l3.target));
    const connected = connectedIds(data.relations);
    orphans = new Set(incoming.filter((n2) => !connected.has(n2.id) && n2.entity_type !== "project").map((n2) => n2.id));
    relCount = new Map(incoming.map((n2) => [n2.id, 0]));
    data.relations.forEach((r3) => {
      const source = nodeKey(r3.project, r3.source), target = nodeKey(targetProject(r3), r3.target);
      if (relCount.has(source)) relCount.set(source, relCount.get(source) + 1);
      if (relCount.has(target)) relCount.set(target, relCount.get(target) + 1);
    });
    const oldNodeIds = new Set(nodes.map((n2) => n2.id));
    const oldLinkKeys = new Set(links.map((d3) => (d3.source.id || d3.source) + "-" + (d3.target.id || d3.target) + "-" + d3.type));
    const newLinkKeys = new Set(newLinks.map((d3) => d3.source + "-" + d3.target + "-" + d3.type));
    const topologyChanged = incoming.length !== oldNodeIds.size || incoming.some((n2) => !oldNodeIds.has(n2.id)) || newLinkKeys.size !== oldLinkKeys.size || [...newLinkKeys].some((k4) => !oldLinkKeys.has(k4));
    const oldMap = new Map(nodes.map((n2) => [n2.id, n2]));
    nodes = incoming.map((n2) => {
      const old = oldMap.get(n2.id);
      if (old) {
        Object.assign(old, { name: n2.name, entity_type: n2.entity_type, status: n2.status, vote_score: n2.vote_score });
        return old;
      }
      return n2;
    });
    if (topologyChanged || !simulation2) links = newLinks;
    linkSel = linkLayer.selectAll(".link").data(links, (d3) => d3.source.id || d3.source + "-" + (d3.target.id || d3.target) + "-" + d3.type).join("line").attr("class", "link").attr("stroke", LINK_COLOUR).attr("stroke-opacity", LINK_OPACITY);
    labelSel = labelLayer.selectAll(".link-label").data(links, (d3) => d3.source.id || d3.source + "-" + (d3.target.id || d3.target) + "-" + d3.type).join("text").attr("class", "link-label").text((d3) => d3.type);
    nodeSel = nodeLayer.selectAll(".node").data(nodes, (d3) => d3.id).join(
      (enter) => {
        const grp = enter.append("g");
        grp.append("circle");
        grp.append("text");
        return grp;
      },
      (update) => update,
      (exit) => exit.remove()
    );
    nodeSel.attr("class", nodeClass).on("click", (_e, d3) => selectNode(d3));
    nodeSel.select("circle").attr("r", nodeRadius).attr("fill", (d3) => TYPE_COLOURS[d3.entity_type] || fallbackColour).attr("stroke", (d3) => d3.status ? statusColours[d3.status] || "#30363d" : "#30363d");
    nodeSel.select("text").attr("dx", (d3) => 3 + nodeRadius(d3)).attr("dy", 4).text((d3) => d3.name.length > 40 ? d3.name.slice(0, 37) + "..." : d3.name);
    if (!simulation2) {
      simulation2 = simulation(nodes).force("link", link(links).id((d3) => d3.id).distance(LINK_DISTANCE).strength(LINK_STRENGTH)).force("charge", manyBody().strength(-120)).force("center", center(width() / 2, height() / 2)).force("x", x(width() / 2).strength(GRAVITY)).force("y", y(height() / 2).strength(GRAVITY)).force("collision", forceCollideApart(COMPONENT_GAP).radius((d3) => 5 + nodeRadius(d3))).on("tick", ticked).on("end", settled).stop();
      simulation2.force("collision").components(nodes, links);
      setLayoutState("laying-out");
      layoutStart = performance.now();
      layoutFrameId = requestAnimationFrame(layoutOffscreen);
    } else if (topologyChanged) {
      simulation2.nodes(nodes);
      simulation2.force("link").links(links);
      simulation2.force("collision").radius((d3) => 5 + nodeRadius(d3)).components(nodes, links);
      simulation2.alpha(0.05);
      if (!tickLoop && svg.attr("data-layout") !== "laying-out") simulation2.restart();
    }
    updateZoomExtent();
    labelOrder = nodes.slice().sort((a6, b) => (relCount.get(b.id) || 0) - (relCount.get(a6.id) || 0));
    updateSvgLabels();
    applySearchRings();
    applyDemotedRings();
  }
  function selectNode(d3) {
    location.hash = routeTo(d3.project, d3.name);
  }
  function openEntity(d3) {
    selectedNode = nodeKey(d3.project, d3.name);
    showPanel(d3);
    updateSelection();
    const near = /* @__PURE__ */ new Set([selectedNode, ...links.filter(touchesSelection).flatMap((l3) => [l3.source.id, l3.target.id])]);
    refitView = false;
    if (simulation2 && simulation2.alpha() > simulation2.alphaMin()) focusIds = near;
    else fitView(nodes.filter((n2) => near.has(n2.id)), FIT_MS);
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
  function drawEgo(d3) {
    if (!currentData) return;
    renderEgo({
      svg: document.getElementById("ego"),
      caption: document.getElementById("ego-caption"),
      entity: d3,
      relations: currentData.relations,
      entities: currentData.entities,
      hops: egoHops,
      onSelect: (name) => {
        location.hash = routeTo(d3.project, name);
      }
    });
  }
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
    document.getElementById("home").innerHTML = `<h2>Open work</h2>` + (groups.length ? groups.map((g4) => `<h4>${escapeHtml(g4.project)}</h4>` + g4.entities.map((e3) => `<div class="work"><a href="${escapeHtml(routeTo(e3.project, e3.name))}">${escapeHtml(e3.name)}</a><span class="sub">${escapeHtml(e3.status)} · updated ${escapeHtml((e3.updated_at || "").slice(0, 10))}</span></div>`).join("")).join("") : `<p class="work">Nothing in progress or blocked.</p>`);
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
    const w2 = width(), h3 = height(), t5 = viewTransform, pad = 40 + 2 * 25;
    const x0 = -t5.x / t5.k - pad, y0 = -t5.y / t5.k - pad, x1 = (w2 - t5.x) / t5.k + pad, y1 = (h3 - t5.y) / t5.k + pad;
    return (x4, y5) => (x4 < x0 ? 1 : x4 > x1 ? 2 : 0) | (y5 < y0 ? 4 : y5 > y1 ? 8 : 0);
  }
  function labelledNodes(outcode) {
    const t5 = Math.max(0, Math.log(viewTransform.k / ZOOM_MIN)) / Math.log(ZOOM_MAX / ZOOM_MIN);
    const limit = Math.round(NODE_LABELS_MIN * Math.pow(NODE_LABELS_MAX / NODE_LABELS_MIN, t5));
    const k4 = viewTransform.k, scale = Math.max(k4, 1), cellW = LABEL_CELL_WIDTHS * 10 * scale / k4, cellH = LABEL_CELL_HEIGHTS * 10 * scale / k4;
    const u3 = 10 / Math.min(k4, 1), placed = /* @__PURE__ */ new Map(), bucket = (x4, y5) => Math.floor(x4 / cellW) * 65536 + Math.floor(y5 / cellH);
    const labelWidth = (d3) => nodeRadius(d3) + 3 + Math.min(d3.name.length, 40) * LABEL_CHAR_EM * u3;
    const fits = (d3) => {
      for (let dx = -2; dx <= 2; dx++) for (let dy = -1; dy <= 1; dy++) {
        if ((placed.get(bucket(d3.x + dx * cellW, d3.y + dy * cellH)) || []).some((e3) => Math.abs(e3.y - d3.y) < cellH && e3.x < d3.x + labelWidth(d3) && d3.x < e3.x + labelWidth(e3))) return false;
      }
      return true;
    };
    const pick = (candidates, max) => {
      const out = [];
      for (const wasHeld of [true, false]) candidates.forEach((d3) => {
        if (heldLabels.has(d3.id) !== wasHeld || out.length >= max || !fits(d3)) return;
        const key = bucket(d3.x, d3.y);
        placed.set(key, (placed.get(key) || []).concat(d3));
        out.push(d3);
      });
      return out;
    };
    const inView = labelOrder.filter((d3) => !outcode(d3.x, d3.y)), isProject = (d3) => d3.entity_type === "project";
    const projects = pick(inView.filter(isProject), PROJECT_LABELS_MAX), others = inView.filter((d3) => !isProject(d3));
    const extra = k4 > 1 ? Math.ceil(Math.min(1, (k4 - 1) / (LABEL_ALL_ZOOM - 1)) * Math.max(0, others.length - limit)) : 0;
    const all = pick(others, Math.min(limit + extra, NODE_LABELS_HARD_MAX)).concat(projects);
    heldLabels = new Set(all.map((d3) => d3.id));
    return all;
  }
  function updateSvgLabels() {
    svg.classed("labels-off", linkLabelsHidden()).classed("gradual-labels", largeGraph()).style("--label-px", largeGraph() ? `${10 / Math.min(viewTransform.k, 1)}px` : null);
    if (!nodeSel || canvasMode) return;
    const outcode = viewOutcode();
    const next = new Set(largeGraph() ? labelledNodes(outcode).map((d3) => d3.id) : []);
    const changed = new Set([...labelledIds].filter((id2) => !next.has(id2)).concat([...next].filter((id2) => !labelledIds.has(id2))));
    labelledIds = next;
    if (changed.size) nodeSel.filter((d3) => changed.has(d3.id)).classed("labelled", (d3) => next.has(d3.id));
  }
  function setCanvasMode(on) {
    if (on === canvasMode) return;
    canvasMode = on;
    canvas.hidden = !on;
    svg.classed("canvas-mode", on);
  }
  svg.on("click.canvas", (e3) => {
    const d3 = canvasMode && nodeUnder(e3);
    if (d3) selectNode(d3);
  });
  var CANVAS_FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif";
  function drawNodeRing(d3, r3, colour, lineWidth, dash) {
    ctx.beginPath();
    ctx.arc(d3.x, d3.y, r3, 0, 2 * Math.PI);
    ctx.strokeStyle = colour;
    ctx.lineWidth = lineWidth;
    ctx.setLineDash(dash);
    ctx.stroke();
  }
  function drawCanvas() {
    const w2 = width(), h3 = height(), dpr = window.devicePixelRatio || 1, t5 = viewTransform;
    if (canvas.width !== Math.round(w2 * dpr) || canvas.height !== Math.round(h3 * dpr)) {
      canvas.width = Math.round(w2 * dpr);
      canvas.height = Math.round(h3 * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w2, h3);
    ctx.translate(t5.x, t5.y);
    ctx.scale(t5.k, t5.k);
    const outcode = viewOutcode();
    ctx.globalAlpha = LINK_OPACITY;
    ctx.strokeStyle = LINK_COLOUR;
    ctx.lineWidth = linkPx();
    ctx.setLineDash([]);
    ctx.beginPath();
    links.forEach((l3) => {
      if (outcode(l3.source.x, l3.source.y) & outcode(l3.target.x, l3.target.y)) return;
      ctx.moveTo(l3.source.x, l3.source.y);
      ctx.lineTo(l3.target.x, l3.target.y);
    });
    ctx.stroke();
    ctx.globalAlpha = 1;
    if (selectedNode) {
      ctx.strokeStyle = LINK_HIGHLIGHT;
      ctx.lineWidth = 2 * linkPx();
      ctx.beginPath();
      links.filter(touchesSelection).forEach((l3) => {
        ctx.moveTo(l3.source.x, l3.source.y);
        ctx.lineTo(l3.target.x, l3.target.y);
      });
      ctx.stroke();
    }
    ctx.textBaseline = "alphabetic";
    if (!linkLabelsHidden()) {
      ctx.font = `9px ${CANVAS_FONT}`;
      ctx.fillStyle = MUTED_COLOUR;
      links.forEach((l3) => {
        if (outcode(l3.source.x, l3.source.y) & outcode(l3.target.x, l3.target.y)) return;
        ctx.fillText(l3.type, (l3.source.x + l3.target.x) / 2, (l3.source.y + l3.target.y) / 2);
      });
    }
    const visible = nodes.filter((d3) => !outcode(d3.x, d3.y));
    visible.forEach((d3) => {
      const r3 = nodeRadius(d3);
      ctx.globalAlpha = searchRankByName.size && !searchRankByName.has(d3.id) ? SEARCH_DIM : 1;
      ctx.beginPath();
      ctx.arc(d3.x, d3.y, r3, 0, 2 * Math.PI);
      ctx.fillStyle = TYPE_COLOURS[d3.entity_type] || fallbackColour;
      ctx.fill();
      const demoted = (d3.vote_score || 0) < 0;
      if (d3.id === selectedNode) drawNodeRing(d3, r3, "#f0f6fc", 3, []);
      else if (demoted) drawNodeRing(d3, r3, "#d29922", 1.5, [2, 2]);
      else if (orphans.has(d3.id)) drawNodeRing(d3, r3, "#f85149", 1.5, [4, 2]);
      else drawNodeRing(d3, r3, d3.status ? statusColours[d3.status] || "#30363d" : "#30363d", 1.5, []);
      if (demoted) drawNodeRing(d3, r3 + 3, "#d29922", 1.5, [2, 2]);
      if (searchRankByName.has(d3.id)) drawNodeRing(d3, r3 + 6, "#58a6ff", 3, []);
    });
    ctx.globalAlpha = 1;
    labelledNodes(outcode).forEach((d3) => {
      const project = d3.entity_type === "project";
      ctx.font = `${project ? "600 " : ""}${10 / Math.min(t5.k, 1)}px ${CANVAS_FONT}`;
      ctx.fillStyle = project ? "#c9d1d9" : "#8b949e";
      ctx.fillText(d3.name.length > 40 ? d3.name.slice(0, 37) + "..." : d3.name, d3.x + 3 + nodeRadius(d3), d3.y + 4);
    });
    drawCanvasPulses();
    ctx.font = `bold 9px ${CANVAS_FONT}`;
    ctx.fillStyle = "#58a6ff";
    visible.forEach((d3) => {
      if (searchRankByName.has(d3.id)) ctx.fillText(searchRankByName.get(d3.id), d3.x - (nodeRadius(d3) + 14), d3.y - (nodeRadius(d3) + 6));
    });
  }
  function syncSvg() {
    linkSel.attr("x1", (d3) => d3.source.x).attr("y1", (d3) => d3.source.y).attr("x2", (d3) => d3.target.x).attr("y2", (d3) => d3.target.y);
    labelSel.attr("x", (d3) => (d3.source.x + d3.target.x) / 2).attr("y", (d3) => (d3.source.y + d3.target.y) / 2);
    nodeSel.attr("transform", (d3) => `translate(${d3.x},${d3.y})`);
  }
  function settled() {
    updateZoomExtent();
    let fit = null;
    const gen = layoutGen;
    if (refitView) {
      refitView = false;
      fit = fitView(nodes, FIT_MS);
    } else if (focusIds) {
      fit = fitView(nodes.filter((n2) => focusIds.has(n2.id)), FIT_MS);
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
  function dragStart(e3) {
    refitView = false;
    svg.interrupt();
    dragHeated = false;
    e3.subject.fx = e3.subject.x;
    e3.subject.fy = e3.subject.y;
  }
  function dragged(e3) {
    if (!dragHeated) heatDrag();
    e3.subject.fx = e3.subject.x = e3.x;
    e3.subject.fy = e3.subject.y = e3.y;
  }
  function dragEnd(e3) {
    if (!e3.active && simulation2 && dragHeated) {
      simulation2.alphaTarget(0);
      if (!tickLoop) simulation2.restart();
    }
    e3.subject.fx = null;
    e3.subject.fy = null;
  }
  svg.call(drag().container(g3.node()).subject((e3) => nodeAt(e3.x, e3.y)).on("start", dragStart).on("drag", dragged).on("end", dragEnd));
  var detailSection = document.getElementById("detail");
  function renderDetail() {
    const d3 = panelDatum;
    Q(k(DetailPanel, {
      entity: d3,
      relations: currentData ? neighbourhood(currentData.relations, d3.project, d3.name) : [],
      paths: pathsByProject[d3.project] || [],
      voteSize,
      maxVoteSize: MAX_VOTE_MAGNITUDE,
      egoHops,
      mergeSource,
      routeTo,
      onClose: () => {
        location.hash = routeTo(shownProject);
      },
      onVoteSize: (size) => {
        voteSize = size;
        renderDetail();
      },
      onHops: (hops) => {
        egoHops = hops;
        renderDetail();
        drawEgo(d3);
      },
      onVote: castVote,
      onObservationVote: castObservationVote,
      onArmMerge: (hash) => {
        mergeSource = hash;
        renderDetail();
      },
      onMerge: castObservationMerge
    }), detailSection);
  }
  function showPanel(d3) {
    panelDatum = d3;
    mergeSource = null;
    renderDetail();
    loadObservations(d3);
    document.getElementById("home").hidden = true;
    detailSection.hidden = false;
    document.body.classList.add("detail-open");
    drawEgo(d3);
  }
  async function loadObservations(d3) {
    const version = touchObservations(d3);
    try {
      const { observations } = await getJson(`/api/entity?project=${encodeURIComponent(d3.project)}&name=${encodeURIComponent(d3.name)}`);
      if (d3.obsVersion !== version) return;
      d3.observations = observations;
      if (panelDatum === d3) renderDetail();
    } catch {
    }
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
    canvasPulses = canvasPulses.filter((p3) => now2 - p3.start < PULSE_MS);
    drawCanvas();
    pulseFrameId = canvasPulses.length && canvasMode ? requestAnimationFrame(pulseFrame) : 0;
  }
  function drawCanvasPulses() {
    const now2 = performance.now();
    canvasPulses.forEach((p3) => {
      const fade = cubicOut(Math.min(1, (now2 - p3.start) / PULSE_MS));
      ctx.globalAlpha = 0.7 * (1 - fade);
      ctx.lineWidth = 2 - 1.5 * fade;
      drawNodeRing(p3.d, nodeRadius(p3.d) + RIPPLE_GROW_PX * fade, p3.colour, ctx.lineWidth, []);
    });
    ctx.globalAlpha = 1;
  }
  function pulseNode(name, ev) {
    const colour = KIND_COLOURS[ev.kind] || fallbackColour;
    if (!nodeSel) return;
    if (canvasMode) {
      for (const d3 of nodes.filter((d4) => eventMatchesNode(d4, ev, name))) canvasPulses.push({ d: d3, colour, start: performance.now() });
      if (!pulseFrameId) pulseFrameId = requestAnimationFrame(pulseFrame);
      return;
    }
    nodeSel.filter((d3) => eventMatchesNode(d3, ev, name)).each(function(d3) {
      const grp = select(this);
      grp.style("--glow", colour).classed("activity", false);
      this.getBoundingClientRect();
      grp.classed("activity", true);
      setTimeout(() => grp.classed("activity", false), 1500);
      grp.append("circle").attr("class", "ripple").attr("r", nodeRadius(d3)).attr("stroke", colour).attr("stroke-width", 2).attr("stroke-opacity", 0.7).transition().duration(1500).ease(cubicOut).attr("r", nodeRadius(d3) + 55).attr("stroke-opacity", 0).attr("stroke-width", 0.5).remove();
    });
  }
  function focusOn(events) {
    if (!document.getElementById("follow").checked) return;
    if (Date.now() - lastUserInteract < FOLLOW_COOLDOWN) return;
    const hits = nodes.filter((d3) => Number.isFinite(d3.x) && Number.isFinite(d3.y) && events.some((ev) => ev.entities.some((name) => eventMatchesNode(d3, ev, name))));
    if (hits.length) fitView(hits, FIT_MS);
  }
  function fitView(ds, duration) {
    if (!ds.length) return null;
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    ds.forEach((d3) => {
      const r3 = nodeRadius(d3) + 30;
      minX = Math.min(minX, d3.x - r3);
      maxX = Math.max(maxX, d3.x + r3);
      minY = Math.min(minY, d3.y - r3);
      maxY = Math.max(maxY, d3.y + r3);
    });
    const cx = (minX + maxX) / 2, cy = (minY + maxY) / 2;
    const fit = Math.min(width() / Math.max(maxX - minX, 1), height() / Math.max(maxY - minY, 1));
    const k4 = Math.max(zoomMin, Math.min(FOLLOW_SCALE, fit));
    const t5 = identity2.translate(width() / 2, height() / 2).scale(k4).translate(-cx, -cy);
    if (duration) return svg.transition().duration(duration).ease(cubicOut).call(zoom3.transform, t5);
    svg.call(zoom3.transform, t5);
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
    nodeSel.filter((d3) => searchRankByName.has(d3.id)).each(function(d3) {
      const grp = select(this), r3 = nodeRadius(d3);
      grp.classed("search-hit", true);
      grp.append("circle").attr("class", "search-ring").attr("r", r3 + 6).attr("stroke-width", 3);
      grp.append("text").attr("class", "search-badge").attr("dx", -(r3 + 14)).attr("dy", -(r3 + 6)).text(searchRankByName.get(d3.id));
    });
  }
  function applyDemotedRings() {
    if (!nodeSel) return;
    nodeSel.classed("demoted", false);
    nodeLayer.selectAll(".demoted-ring").remove();
    nodeSel.filter((d3) => (d3.vote_score || 0) < 0).each(function(d3) {
      const grp = select(this), r3 = nodeRadius(d3);
      grp.classed("demoted", true);
      grp.append("circle").attr("class", "demoted-ring").attr("r", r3 + 3).attr("stroke-width", 1.5);
    });
  }
  var STATUSES = CONFIG.statuses;
  var LIST_PAGE = 100;
  var SEARCH_DEBOUNCE_MS = 200;
  var listLimit = LIST_PAGE;
  var searchSeq = 0;
  var searchTimer = 0;
  var pressedChips = { type: /* @__PURE__ */ new Set(), status: /* @__PURE__ */ new Set(), provenance: /* @__PURE__ */ new Set() };
  var searchText = () => document.getElementById("search").value.trim();
  var openRoute = (project, name = "") => {
    location.hash = routeTo(project, name);
  };
  document.querySelector(".skip").onclick = (e3) => {
    e3.preventDefault();
    document.getElementById("search").focus();
  };
  var keepOffered = (values, offered) => {
    const names = new Set(offered.map(([value2]) => value2));
    values.forEach((value2) => {
      if (!names.has(value2)) values.delete(value2);
    });
  };
  function renderFacets(source, searching) {
    const inProject = shownProject ? source.filter((e3) => e3.project === shownProject) : source;
    const statusCounts = new Map(facetCounts(inProject, (e3) => [e3.status]));
    const types = facetCounts(inProject, (e3) => [e3.entity_type]), provenances = searching ? facetCounts(inProject, hitProvenances) : null;
    keepOffered(pressedChips.type, types);
    if (provenances) keepOffered(pressedChips.provenance, provenances);
    Q(k(Facets, {
      projects: facetCounts(source, (e3) => [e3.project]),
      types,
      statuses: STATUSES.map((status) => [status, statusCounts.get(status) || 0]),
      provenances,
      shownProject,
      pressed: pressedChips,
      onProject: (project) => openRoute(project === shownProject ? "" : project),
      onToggle: (facet, value2) => {
        const values = pressedChips[facet];
        if (!values.delete(value2)) values.add(value2);
        listLimit = LIST_PAGE;
        renderList();
      },
      onClear: () => {
        for (const values of Object.values(pressedChips)) values.clear();
        listLimit = LIST_PAGE;
        if (shownProject) openRoute("");
        else renderList();
      }
    }), document.getElementById("facets"));
  }
  function renderList() {
    const searching = !!searchText();
    const source = searching ? searchHits : currentData ? currentData.entities.slice().sort((a6, b) => (b.updated_at || "").localeCompare(a6.updated_at || "")) : [];
    renderFacets(source, searching);
    const rows = filterByProvenance(
      filterEntities(source, { project: shownProject, types: pressedChips.type, statuses: pressedChips.status }),
      searching ? pressedChips.provenance : /* @__PURE__ */ new Set()
    );
    Q(k(Results, {
      rows,
      limit: listLimit,
      searching,
      selected: parseRoute(location.hash),
      onOpen: openRoute,
      onMore: () => {
        listLimit += LIST_PAGE;
        renderList();
      },
      empty: !currentData && !searching ? "Loading memory..." : searching ? `Nothing matches “${searchText()}”${source.length ? " with these filters" : ""}. Try fewer words, or turn off match all terms.` : "No entities match these filters.",
      summary: searching ? `${rows.length} shown, filtered from top ${searchHits.length} matches` : `${rows.length} entities, newest first`
    }), document.getElementById("results"));
  }
  function renderResults(hits) {
    searchHits = hits;
    searchRankByName = new Map(hits.map((h3) => [nodeKey(h3.project, h3.name), h3.rank]));
    applySearchRings();
    if (canvasMode) drawCanvas();
    listLimit = LIST_PAGE;
    renderList();
  }
  async function runSearch() {
    const q2 = searchText(), seq = ++searchSeq;
    if (!q2) {
      renderResults([]);
      return;
    }
    const params = new URLSearchParams({ q: q2 });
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
  var findEntity = (project, name) => mapView && nodes.find((n2) => n2.id === nodeKey(project, name)) || currentData?.entities.find((e3) => e3.project === project && e3.name === name);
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
  document.addEventListener("keydown", (e3) => {
    const target = e3.target;
    const typing = target.matches("input, textarea, select");
    if (e3.key === "/" && !typing) {
      e3.preventDefault();
      if (mapView) {
        location.hash = formatRoute({ project: shownProject, name: "", map: false });
        applyRoute();
      }
      document.getElementById("search").focus();
      return;
    }
    if (!typing && !e3.ctrlKey && !e3.metaKey && !e3.altKey) {
      if (e3.key === "a") {
        e3.preventDefault();
        setDrawer(!drawerOpen());
        return;
      }
      if (e3.key === "m") {
        e3.preventDefault();
        location.hash = formatRoute({ project: panelDatum ? panelDatum.project : shownProject, name: panelDatum ? panelDatum.name : "", map: !mapView });
        return;
      }
    }
    if (e3.key === "Escape") {
      if (drawerOpen()) setDrawer(false);
      else if (panelDatum) location.hash = routeTo(shownProject);
      else if (typing) target.blur();
      return;
    }
    const inList = target.closest("#entity-list") || target.id === "search";
    if (!inList) return;
    if (e3.key === "ArrowDown" || e3.key === "ArrowUp") {
      e3.preventDefault();
      const items = listItems(), next = moveSelection(items.indexOf(target), e3.key === "ArrowDown" ? 1 : -1, items.length);
      if (next >= 0) items[next].focus();
    } else if (e3.key === "Enter" && target.matches("#entity-list li")) {
      location.hash = routeTo(target.dataset.project, target.dataset.name);
    }
  });
  Q(k(AgentCards, null), document.getElementById("agent-panels"));
  initDream({
    onPassChanged: fetchGraph,
    onSelect: (project, name) => {
      location.hash = routeTo(project, name);
    }
  });
  loadProjects().catch((e3) => {
    document.getElementById("status").textContent = "error: " + e3.message;
  });
})();
