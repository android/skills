#!/usr/bin/env python3
"""Compose Material 2 to Material 3 (androidx.compose.material3) classifier.

Scans Android module directories for Jetpack Compose Material 2
(`androidx.compose.material`) usage, Gradle dependencies, theme bridges,
blocked no-recipe containers, and non-mobile Compose platforms, then prints a
deterministic migration triage and verification report.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import os
import re
import sys
from typing import Any

_M2_PKG = "androidx.compose.material"
_M3_PKG = "androidx.compose.material3"

_ALLOWED_M2_PREFIXES = (
    "androidx.compose.material.icons.",
    "androidx.compose.material3.",
)

_PULLREFRESH_SYMBOLS = frozenset({
    "pullRefresh",
    "PullRefreshIndicator",
    "PullRefreshState",
    "PullRefreshDefaults",
    "rememberPullRefreshState",
})

_RIPPLE_SUBPKG_SYMBOLS = frozenset({
    "rememberRipple",
    "RippleTheme",
    "LocalRippleTheme",
    "RippleAlpha",
})

_RIPPLE_SYMBOLS = _RIPPLE_SUBPKG_SYMBOLS | frozenset({
    "LocalRippleConfiguration",
    "RippleConfiguration",
    "ripple",
})

_TIER_3_SYMBOLS = (
    _PULLREFRESH_SYMBOLS
    | frozenset({
        "ModalBottomSheetLayout",
        "ModalBottomSheetState",
        "ModalBottomSheetValue",
        "rememberModalBottomSheetState",
        "Scaffold",
        "ScaffoldState",
        "rememberScaffoldState",
        "SnackbarHost",
        "SnackbarHostState",
        "SnackbarData",
        "SnackbarDuration",
        "SnackbarResult",
        "DrawerState",
        "DrawerValue",
        "rememberDrawerState",
        "ModalDrawer",
        "lightColors",
        "darkColors",
        "Colors",
        "Shapes",
        "SwipeToDismiss",
        "DismissState",
        "rememberDismissState",
        "DismissDirection",
        "DismissValue",
        "BottomNavigation",
        "BottomNavigationItem",
        "BottomSheetScaffold",
        "BottomSheetScaffoldState",
        "rememberBottomSheetScaffoldState",
        "BottomSheetState",
        "BottomSheetValue",
        "rememberBottomSheetState",
        "swipeable",
        "SwipeableState",
        "rememberSwipeableState",
    })
)

_TIER_3_NO_RECIPE_SYMBOLS = frozenset({
    "BackdropScaffold",
    "BackdropScaffoldState",
    "BackdropValue",
    "BackdropScaffoldDefaults",
    "rememberBackdropScaffoldState",
    "BottomDrawer",
    "BottomDrawerState",
    "BottomDrawerValue",
    "rememberBottomDrawerState",
})

_NO_RECIPE_ALLOWED_SYMBOLS = _TIER_3_NO_RECIPE_SYMBOLS | frozenset({
    "ExperimentalMaterialApi",
    "DrawerDefaults",
    "Text",
    "Icon",
    "LocalContentColor",
})

_TIER_2_SYMBOLS = frozenset({
    "Surface",
    "Card",
    "Divider",
    "TextField",
    "OutlinedTextField",
    "TextFieldDefaults",
    "DropdownMenuItem",
    "ExposedDropdownMenuBox",
    "Button",
    "OutlinedButton",
    "TextButton",
    "ButtonDefaults",
    "FloatingActionButton",
    "ExtendedFloatingActionButton",
    "LinearProgressIndicator",
    "CircularProgressIndicator",
    "ProgressIndicatorDefaults",
    "TopAppBar",
    "BottomAppBar",
    "NavigationRail",
    "NavigationRailItem",
    "TabRow",
    "ScrollableTabRow",
    "TabRowDefaults",
    "AlertDialog",
    "Checkbox",
    "CheckboxDefaults",
    "TriStateCheckbox",
    "RadioButton",
    "RadioButtonDefaults",
    "Switch",
    "SwitchDefaults",
    "Slider",
    "SliderDefaults",
    "RangeSlider",
    "Snackbar",
    "Chip",
    "FilterChip",
    "ListItem",
    "Badge",
    "BadgedBox",
    "Typography",
    "MaterialTheme.colors",
    "MaterialTheme.typography",
})

_TIER_1_SYMBOLS = (
    _RIPPLE_SYMBOLS
    | frozenset({
        "Text",
        "Icon",
        "IconButton",
        "DropdownMenu",
        "ContentAlpha",
        "LocalContentAlpha",
        "LocalContentColor",
        "LocalTextStyle",
        "ProvideTextStyle",
        "contentColorFor",
        "MaterialTheme",
        "ExperimentalMaterialApi",
    })
)

_BRIDGE_ALLOWED_SYMBOLS = frozenset({
    "MaterialTheme",
    "lightColors",
    "darkColors",
    "Colors",
    "Typography",
    "Shapes",
    "LocalContentColor",
    "LocalContentAlpha",
    "ContentAlpha",
    "LocalTextStyle",
    "ProvideTextStyle",
    "LocalRippleConfiguration",
    "RippleConfiguration",
    "RippleTheme",
    "LocalRippleTheme",
    "RippleAlpha",
    "ExperimentalMaterialApi",
})

_ALL_KNOWN_SYMBOLS = (
    _TIER_1_SYMBOLS
    | _TIER_2_SYMBOLS
    | _TIER_3_SYMBOLS
    | _TIER_3_NO_RECIPE_SYMBOLS
)

_NON_MOBILE_PLATFORMS = (
    ("Wear OS", re.compile(r"\bandroidx\.wear\.compose\.material")),
    ("Android TV", re.compile(r"\bandroidx\.tv\.material")),
    ("Android XR", re.compile(r"\bandroidx\.xr\.compose\.material")),
    ("Glance", re.compile(r"\bandroidx\.glance\.material")),
)

_M2_IMPORT_RE = re.compile(
    r"^\s*import\s+(androidx\.compose\.material(?:\.[A-Za-z0-9_.*]+)?)"
    r"(?:\s+as\s+([A-Za-z_]\w*))?\s*;?\s*$",
    re.MULTILINE,
)
_M3_IMPORT_RE = re.compile(
    r"^\s*import\s+(androidx\.compose\.material3(?:\.[A-Za-z0-9_.*]+)?)"
    r"(?:\s+as\s+([A-Za-z_]\w*))?\s*;?\s*$",
    re.MULTILINE,
)
_INLINE_M2_RE = re.compile(
    r"(?<![\w.])androidx\.compose\.material\.(?!icons\b)"
    r"(?:(?:pullrefresh|ripple|navigation)\.)?([A-Za-z_]\w*)"
)
_INLINE_M3_RE = re.compile(r"(?<![\w.])androidx\.compose\.material3\.")
_LEGACY_ICONS_RE = re.compile(r"(?<![\w.])androidx\.compose\.material\.icons\.")
_M2_TYPO_TOKENS = (
    r"(?:h[1-6]|subtitle[12]|body[12]|button|caption|overline)"
)
_M2_PULLREFRESH_RE = re.compile(
    r"(?<![\w.])androidx\.compose\.material\.pullrefresh\."
)
_M2_RIPPLE_RE = re.compile(
    r"(?<![\w.])androidx\.compose\.material\."
    r"(?:ripple\b|RippleConfiguration\b|LocalRippleConfiguration\b)"
)
_BRIDGE_TODO_RE = re.compile(
    r"\bTODO\([^)\n]*\)[^\n]*(?:\bM2\b|Material\s*2|\bbridge\b|\bprovision\b)"
    r"|\bTODO\b[^\n]*(?:\bM2\b|Material\s*2|\bbridge\b|\bprovision\b)",
    re.IGNORECASE,
)
_GRADLE_M2_COORD_RE = re.compile(
    r"androidx\.compose\.material:material(?:['\"\s):,]|$)"
    r"|androidx-compose-material(?![A-Za-z0-9_-])"
    r"|libs\.androidx\.compose\.material"
    r"(?![A-Za-z0-9_]|\.(?!get\b|asProvider\b))"
)
_GRADLE_GROUP_M2_RE = re.compile(
    r"\bgroup\s*[:=]\s*[\"']androidx\.compose\.material[\"']"
)
_GRADLE_NAME_M2_RE = re.compile(r"\bname\s*[:=]\s*[\"']material[\"']")
_M3_THEME_ARGS = frozenset({"colorScheme"})
_BRIDGE_LOCALS = (
    "LocalContentColor",
    "LocalContentAlpha",
    "LocalTextStyle",
    "LocalRippleConfiguration",
    "LocalRippleTheme",
)


def _scan_kotlin(
    source: str,
    start: int,
    out: list[str],
    comments: list[str],
    stop_at_brace: bool = False,
) -> int:
  """Scans Kotlin code, masking comments/strings and collecting comments."""
  i = start
  n = len(source)
  brace_depth = 0
  in_line_comment_run = False
  while i < n:
    ch = source[i]
    nxt = source[i + 1] if i + 1 < n else ""
    if stop_at_brace:
      if ch == "{":
        brace_depth += 1
      elif ch == "}":
        if brace_depth == 0:
          out.append("}")
          return i + 1
        brace_depth -= 1
    if ch == "/" and nxt == "/":
      c_start = i + 2
      while i < n and source[i] != "\n":
        out.append(" ")
        i += 1
      piece = source[c_start:i].strip()
      if piece:
        if in_line_comment_run and comments:
          comments[-1] = f"{comments[-1]} {piece}"
        else:
          comments.append(piece)
        in_line_comment_run = True
    elif ch == "/" and nxt == "*":
      in_line_comment_run = False
      c_start = i + 2
      out.extend((" ", " "))
      i += 2
      depth = 1
      while i < n and depth > 0:
        if source[i] == "/" and i + 1 < n and source[i + 1] == "*":
          depth += 1
          out.extend((" ", " "))
          i += 2
        elif source[i] == "*" and i + 1 < n and source[i + 1] == "/":
          depth -= 1
          out.extend((" ", " "))
          i += 2
        else:
          out.append("\n" if source[i] == "\n" else " ")
          i += 1
      c_end = max(c_start, i - 2)
      block_txt = " ".join(source[c_start:c_end].split())
      if block_txt:
        comments.append(block_txt)
    elif source[i : i + 3] == '"""':
      in_line_comment_run = False
      out.extend((" ", " ", " "))
      i += 3
      while i < n and source[i : i + 3] != '"""':
        if source[i : i + 2] == "${":
          out.extend(("$", "{"))
          i = _scan_kotlin(source, i + 2, out, comments, stop_at_brace=True)
        else:
          out.append("\n" if source[i] == "\n" else " ")
          i += 1
      while i < n and source[i] == '"':
        out.append(" ")
        i += 1
    elif ch == '"':
      in_line_comment_run = False
      out.append(" ")
      i += 1
      while i < n and source[i] not in ('"', "\n"):
        if source[i] == "\\" and i + 1 < n and source[i + 1] != "\n":
          out.extend((" ", " "))
          i += 2
        elif source[i : i + 2] == "${":
          out.extend(("$", "{"))
          i = _scan_kotlin(source, i + 2, out, comments, stop_at_brace=True)
        else:
          out.append(" ")
          i += 1
      if i < n and source[i] == '"':
        out.append(" ")
        i += 1
    elif ch == "`":
      in_line_comment_run = False
      out.append(" ")
      i += 1
      while i < n and source[i] not in ("`", "\n"):
        out.append(" ")
        i += 1
      if i < n and source[i] == "`":
        out.append(" ")
        i += 1
    elif ch == "'":
      in_line_comment_run = False
      out.append(" ")
      i += 1
      while i < n and source[i] not in ("'", "\n"):
        if source[i] == "\\" and i + 1 < n and source[i + 1] != "\n":
          out.extend((" ", " "))
          i += 2
        else:
          out.append(" ")
          i += 1
      if i < n and source[i] == "'":
        out.append(" ")
        i += 1
    else:
      if not ch.isspace():
        in_line_comment_run = False
      out.append(ch)
      i += 1
  return i


def _mask_kotlin(source: str) -> tuple[str, str]:
  """Masks comments/strings/backticks and returns `(masked, comment_lines)`."""
  out: list[str] = []
  comments: list[str] = []
  _scan_kotlin(source, 0, out, comments)
  return "".join(out), "\n".join(comments)


def _strip_imports(masked: str) -> str:
  """Blanks out import lines while preserving line numbers."""
  lines = masked.splitlines(keepends=True)
  return "".join(
      "\n" if re.match(r"^\s*import\s", line) else line for line in lines
  )


def _import_name(content: str, pkg: str, symbol: str) -> str | None:
  """Returns the local name bound to `pkg.symbol`, or None if not imported."""
  match = re.search(
      rf"^\s*import\s+{re.escape(pkg)}\.{re.escape(symbol)}"
      r"(?:\s+as\s+([A-Za-z_]\w*))?\s*;?\s*$",
      content,
      re.MULTILINE,
  )
  if not match:
    return None
  return match.group(1) or symbol


def _has_wildcard_import(content: str, pkg: str) -> bool:
  """Returns whether `content` has `import <pkg>.*`."""
  return bool(
      re.search(
          rf"^\s*import\s+{re.escape(pkg)}\.\*\s*;?\s*$",
          content,
          re.MULTILINE,
      )
  )


def _import_origin(content: str, symbol: str) -> str | None:
  """Returns 'M3' or 'M2' for an unaliased import (explicit > wildcard)."""
  for pkg, origin in ((_M3_PKG, "M3"), (_M2_PKG, "M2")):
    if re.search(
        rf"^\s*import\s+{re.escape(pkg)}\.{re.escape(symbol)}\s*;?\s*$",
        content,
        re.MULTILINE,
    ):
      return origin
  for pkg, origin in ((_M3_PKG, "M3"), (_M2_PKG, "M2")):
    if _has_wildcard_import(content, pkg):
      return origin
  return None


def _top_level_args(text: str, open_paren: int) -> tuple[list[str], int]:
  """Splits a parenthesized call argument list into top-level arguments."""
  args: list[str] = []
  depth = 0
  start = open_paren + 1
  i = open_paren
  n = len(text)
  while i < n:
    ch = text[i]
    if ch in "([{":
      depth += 1
    elif ch in ")]}":
      depth -= 1
      if depth == 0:
        tail = text[start:i].strip()
        if tail:
          args.append(tail)
        return args, i
    elif ch == "," and depth == 1:
      args.append(text[start:i].strip())
      start = i + 1
    i += 1
  return args, n - 1


def _named_args(args: Sequence[str]) -> set[str]:
  """Extracts top-level named parameter identifiers from argument strings."""
  names: set[str] = set()
  for arg in args:
    match = re.match(r"^([A-Za-z_]\w*)\s*=(?!=)", arg)
    if match:
      names.add(match.group(1))
  return names


def _follows_fun_keyword(body: str, pos: int) -> bool:
  """Returns whether `pos` is a Kotlin `fun` declaration name."""
  line_start = body.rfind("\n", 0, pos) + 1
  prefix = body[line_start:pos]
  return bool(re.search(r"\bfun\s+(?:<[^>]*>\s*)?$", prefix))


def _calls_with_named_arg(
    body: str, name: str, arg_names: frozenset[str]
) -> bool:
  """Returns whether a call to `name` passes any argument in `arg_names`."""
  for match in re.finditer(rf"(?<![\w.]){re.escape(name)}\s*\(", body):
    if _follows_fun_keyword(body, match.start()):
      continue
    args, _ = _top_level_args(body, match.end() - 1)
    if not arg_names.isdisjoint(_named_args(args)):
      return True
  return False


def _calls_composable(body: str, name: str) -> bool:
  """Returns whether `body` invokes `name(...)` or `name { ... }`."""
  pattern = r"(?<![\w.])" + re.escape(name) + r"\s*[({]"
  for match in re.finditer(pattern, body):
    if not _follows_fun_keyword(body, match.start()):
      return True
  return False


def _calls_m2_symbol(content: str, body: str, symbol: str) -> bool:
  """Returns whether `body` calls `androidx.compose.material.<symbol>`."""
  if _calls_composable(body, f"{_M2_PKG}.{symbol}"):
    return True
  bound = _import_name(content, _M2_PKG, symbol)
  if bound and _calls_composable(body, bound):
    return True
  if (
      not bound
      and _has_wildcard_import(content, _M2_PKG)
      and _import_name(content, _M3_PKG, symbol) != symbol
      and _calls_composable(body, symbol)
  ):
    return True
  return False


def _defines_m2_theme(content: str, body: str) -> bool:
  """Returns whether the file defines an M2 theme."""
  if _calls_composable(body, f"{_M2_PKG}.MaterialTheme"):
    return True
  m2_theme = _import_name(content, _M2_PKG, "MaterialTheme")
  if m2_theme and _calls_composable(body, m2_theme):
    return True
  has_m2_wc = _has_wildcard_import(content, _M2_PKG)
  has_m3_wc = _has_wildcard_import(content, _M3_PKG)
  m3_explicit = _import_name(content, _M3_PKG, "MaterialTheme")
  if not m2_theme and has_m2_wc and m3_explicit != "MaterialTheme":
    if not has_m3_wc and _calls_composable(body, "MaterialTheme"):
      return True
    if _calls_with_named_arg(body, "MaterialTheme", frozenset({"colors"})):
      return True
  return _calls_m2_symbol(content, body, "lightColors") or _calls_m2_symbol(
      content, body, "darkColors"
  )


def _calls_m3_theme(content: str, body: str) -> bool:
  """Returns whether the file invokes an M3 MaterialTheme."""
  if _calls_composable(body, f"{_M3_PKG}.MaterialTheme"):
    return True
  m3_theme = _import_name(content, _M3_PKG, "MaterialTheme")
  if m3_theme and _calls_composable(body, m3_theme):
    return True
  has_m3_wc = _has_wildcard_import(content, _M3_PKG)
  has_m2_wc = _has_wildcard_import(content, _M2_PKG)
  m2_explicit = _import_name(content, _M2_PKG, "MaterialTheme")
  if not m3_theme and has_m3_wc and m2_explicit != "MaterialTheme":
    if not has_m2_wc and _calls_composable(body, "MaterialTheme"):
      return True
    if _calls_with_named_arg(body, "MaterialTheme", _M3_THEME_ARGS):
      return True
  return False


def _provides_bridge_local(content: str, body: str, pkg: str) -> bool:
  """Returns whether `body` provides an M2 or M3 CompositionLocal overlay."""
  expected_origin = "M3" if pkg == _M3_PKG else "M2"
  other_pkg = _M2_PKG if pkg == _M3_PKG else _M3_PKG
  prov = r"\s+provides(?:Default)?\b"
  for local in _BRIDGE_LOCALS:
    pkgs = (
        (f"{_M2_PKG}.ripple", pkg)
        if (pkg == _M2_PKG and local == "LocalRippleTheme")
        else (pkg,)
    )
    for local_pkg in pkgs:
      if re.search(rf"(?<![\w.]){re.escape(local_pkg)}\.{local}{prov}", body):
        return True
      bound = _import_name(content, local_pkg, local)
      if bound and re.search(rf"(?<![\w.]){re.escape(bound)}{prov}", body):
        return True
      if (
          not bound
          and local_pkg == f"{_M2_PKG}.ripple"
          and _has_wildcard_import(content, local_pkg)
          and re.search(rf"(?<![\w.]){re.escape(local)}{prov}", body)
      ):
        return True
    if (
        _import_origin(content, local) == expected_origin
        and _import_name(content, other_pkg, local) != local
        and re.search(rf"(?<![\w.]){re.escape(local)}{prov}", body)
    ):
      return True
  return False


def _strip_gradle_comments(text: str, is_toml: bool) -> str:
  """Strips comments from Gradle or TOML build files."""
  if is_toml:
    return re.sub(r"#[^\n]*", "", text)
  text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
  return re.sub(r"//[^\n]*", "", text)


def _extract_toml_m2_aliases(text: str) -> list[str]:
  """Extracts version-catalog library aliases mapping to M2 `material`."""
  cleaned = _strip_gradle_comments(text, is_toml=True)
  aliases: list[str] = []
  in_libraries = False
  for line in cleaned.splitlines():
    stripped = line.strip()
    if stripped.startswith("["):
      in_libraries = stripped == "[libraries]"
      continue
    if not in_libraries or "=" not in stripped:
      continue
    alias, rhs = stripped.split("=", 1)
    alias = alias.strip().strip("\"'")
    if not alias:
      continue
    has_coord = bool(
        re.search(
            r"androidx\.compose\.material:material(?:['\"\s):,]|$)", rhs
        )
    )
    has_gn = bool(
        _GRADLE_GROUP_M2_RE.search(rhs) and _GRADLE_NAME_M2_RE.search(rhs)
    )
    if has_coord or has_gn:
      aliases.append(alias)
  return aliases


def _gradle_has_group_name_block(cleaned: str) -> bool:
  """Returns whether any call or table block sets M2 `group` and `name`."""
  for line in cleaned.splitlines():
    for stmt in line.split(";"):
      if _GRADLE_GROUP_M2_RE.search(stmt) and _GRADLE_NAME_M2_RE.search(stmt):
        return True
  pairs = {"(": ")", "[": "]"}
  closers = {")", "]", "}"}
  for match in re.finditer(r"[(\[]", cleaned):
    open_ch = match.group(0)
    close_ch = pairs[open_ch]
    stack = [close_ch]
    direct_chars: list[str] = []
    end = match.start() + 1
    while end < len(cleaned) and stack:
      ch = cleaned[end]
      if ch in ("(", "[", "{"):
        stack.append({"{": "}", "(": ")", "[": "]"}[ch])
        if len(stack) == 2:
          direct_chars.append(" ")
      elif ch in closers:
        if ch == stack[-1]:
          stack.pop()
        else:
          break
      elif len(stack) == 1:
        direct_chars.append(ch)
      end += 1
    if not stack:
      direct = "".join(direct_chars)
      if (
          ";" not in direct
          and _GRADLE_GROUP_M2_RE.search(direct)
          and _GRADLE_NAME_M2_RE.search(direct)
      ):
        return True
  return False


def _gradle_declares_m2(
    text: str, is_toml: bool, extra_aliases: Sequence[str] = ()
) -> bool:
  """Returns whether a Gradle or TOML file declares Material 2."""
  cleaned = _strip_gradle_comments(text, is_toml)
  if _GRADLE_M2_COORD_RE.search(cleaned):
    return True
  if _gradle_has_group_name_block(cleaned):
    return True
  if not is_toml:
    for alias in extra_aliases:
      dotted = re.sub(r"[-_]", ".", alias)
      pat = (
          rf"\blibs\.{re.escape(dotted)}"
          r"(?![A-Za-z0-9_]|\.(?!get\b|asProvider\b))"
      )
      if re.search(pat, cleaned):
        return True
  return False


def analyze_kotlin_file(filepath: str) -> dict[str, Any]:
  """Analyzes a single Kotlin file for Material 2 usage and migration tier."""
  with open(filepath, encoding="utf-8", errors="replace") as f:
    content = f.read()
  masked, comments_text = _mask_kotlin(content)
  body = _strip_imports(masked)

  active_m2_imports: list[str] = []
  m2_symbols: set[str] = set()
  has_top_wildcard = False
  has_pullrefresh_wildcard = False
  has_ripple_wildcard = False

  for match in _M2_IMPORT_RE.finditer(masked):
    imp = match.group(1)
    if any(imp.startswith(prefix) for prefix in _ALLOWED_M2_PREFIXES):
      continue
    active_m2_imports.append(imp)
    if imp == f"{_M2_PKG}.*":
      has_top_wildcard = True
    elif imp == f"{_M2_PKG}.pullrefresh.*":
      has_pullrefresh_wildcard = True
    elif imp == f"{_M2_PKG}.ripple.*":
      has_ripple_wildcard = True
    elif imp.startswith(f"{_M2_PKG}."):
      rel = imp[len(_M2_PKG) + 1 :]
      for subpkg in ("pullrefresh.", "ripple.", "navigation."):
        if rel.startswith(subpkg):
          rel = rel[len(subpkg) :]
          break
      if rel in ("MaterialTheme.colors", "MaterialTheme.typography"):
        m2_symbols.add(rel)
      else:
        head = rel.split(".", 1)[0]
        if head and head != "*":
          m2_symbols.add(head)

  for match in _INLINE_M2_RE.finditer(body):
    m2_symbols.add(match.group(1))

  wildcard_candidates: set[str] = set()
  if has_top_wildcard:
    wildcard_candidates.update(_ALL_KNOWN_SYMBOLS)
  if has_pullrefresh_wildcard:
    wildcard_candidates.update(_PULLREFRESH_SYMBOLS)
  if has_ripple_wildcard:
    wildcard_candidates.update(_RIPPLE_SUBPKG_SYMBOLS)

  for sym in wildcard_candidates:
    if "." in sym:
      continue
    if _import_name(masked, _M3_PKG, sym) == sym:
      continue
    for wmatch in re.finditer(rf"(?<![\w.]){re.escape(sym)}\b", body):
      if not _follows_fun_keyword(body, wmatch.start()):
        m2_symbols.add(sym)
        break

  m2_theme_alias = _import_name(masked, _M2_PKG, "MaterialTheme")
  theme_names = [f"{_M2_PKG}.MaterialTheme"]
  if m2_theme_alias == "MaterialTheme" or (
      has_top_wildcard
      and _import_name(masked, _M3_PKG, "MaterialTheme") != "MaterialTheme"
  ):
    theme_names.append("MaterialTheme")
  if m2_theme_alias and m2_theme_alias != "MaterialTheme":
    theme_names.append(m2_theme_alias)
  theme_pat = "|".join(re.escape(n) for n in theme_names)
  if re.search(rf"(?<![\w.])(?:{theme_pat})\s*\.\s*colors\b", body):
    m2_symbols.add("MaterialTheme.colors")
  typo_pat = (
      rf"(?<![\w.])(?:{theme_pat})\s*\.\s*typography\s*\.\s*{_M2_TYPO_TOKENS}\b"
  )
  if re.search(typo_pat, body):
    m2_symbols.add("MaterialTheme.typography")
  if _M2_PULLREFRESH_RE.search(masked):
    m2_symbols.add("pullRefresh")

  m3_imports = [m.group(1) for m in _M3_IMPORT_RE.finditer(masked)]
  has_inline_m3 = bool(_INLINE_M3_RE.search(body))
  has_m3 = bool(m3_imports or has_inline_m3)
  no_recipe = sorted(m2_symbols & _TIER_3_NO_RECIPE_SYMBOLS)
  tier3 = sorted(m2_symbols & _TIER_3_SYMBOLS)
  tier2 = sorted(m2_symbols & _TIER_2_SYMBOLS)

  has_wildcard = (
      has_top_wildcard or has_pullrefresh_wildcard or has_ripple_wildcard
  )
  display_symbols = sorted(m2_symbols)
  if not active_m2_imports and not m2_symbols:
    tier = 0
  elif tier3 or no_recipe:
    tier = 3
  elif tier2 or (m2_symbols - _ALL_KNOWN_SYMBOLS) or (
      has_top_wildcard and not m2_symbols
  ):
    tier = 2
    if has_top_wildcard and not display_symbols:
      display_symbols = ["* (wildcard)"]
  else:
    tier = 1

  defines_m2 = _defines_m2_theme(masked, body)
  calls_m3 = _calls_m3_theme(masked, body)
  m2_local = _provides_bridge_local(masked, body, _M2_PKG)
  m3_local = _provides_bridge_local(masked, body, _M3_PKG)
  has_bridge_todo = bool(_BRIDGE_TODO_RE.search(comments_text))
  bridge_kept = (
      has_bridge_todo
      and not has_wildcard
      and ((defines_m2 and calls_m3) or (m2_local and m3_local))
      and m2_symbols <= _BRIDGE_ALLOWED_SYMBOLS
  )

  non_mobile = [
      name for name, rx in _NON_MOBILE_PLATFORMS if rx.search(masked)
  ]
  uses_ripple = bool(
      _M2_RIPPLE_RE.search(masked) or (m2_symbols & _RIPPLE_SYMBOLS)
  )
  uses_legacy_icons = bool(_LEGACY_ICONS_RE.search(masked))

  return {
      "file": filepath,
      "tier": tier,
      "active_m2_imports": active_m2_imports,
      "m2_symbols": display_symbols,
      "m3_imports": m3_imports,
      "has_inline_m3": has_inline_m3,
      "is_hybrid": bool((active_m2_imports or m2_symbols) and has_m3),
      "has_wildcard": has_wildcard,
      "tier3_symbols": tier3,
      "no_recipe_symbols": no_recipe,
      "tier2_symbols": tier2,
      "defines_m2_theme": defines_m2,
      "calls_m3_theme": calls_m3,
      "bridge_kept": bridge_kept,
      "uses_ripple": uses_ripple,
      "uses_legacy_icons": uses_legacy_icons,
      "non_mobile_platforms": non_mobile,
  }


def _scan_file(
    full: str,
    seen: set[str],
    kt_reports: list[dict[str, Any]],
    raw_gradle_files: list[tuple[str, bool, str]],
) -> None:
  """Classifies a single Kotlin or Gradle file if applicable."""
  if not os.path.isfile(full):
    return
  real = os.path.realpath(full)
  if real in seen:
    return
  seen.add(real)
  fn = os.path.basename(full)
  try:
    if fn.endswith(".kt"):
      kt_reports.append(analyze_kotlin_file(full))
    elif fn in ("build.gradle", "build.gradle.kts", "libs.versions.toml"):
      with open(full, encoding="utf-8", errors="replace") as f:
        txt = f.read()
      raw_gradle_files.append((full, fn.endswith(".toml"), txt))
  except OSError as exc:
    print(f"WARNING - Skipping unreadable file {full}: {exc}", file=sys.stderr)


def _nearest_module_dir(
    kt_real: str, module_dirs: Sequence[str]
) -> str | None:
  """Returns the deepest scanned Gradle module dir containing `kt_real`."""
  best: str | None = None
  for mod_dir in module_dirs:
    prefix = mod_dir if mod_dir.endswith(os.sep) else mod_dir + os.sep
    if kt_real.startswith(prefix) and (
        best is None or len(mod_dir) > len(best)
    ):
      best = mod_dir
  return best


def scan_directories(roots: Sequence[str]) -> dict[str, Any]:
  """Scans directories or files for Kotlin and Gradle Material usage."""
  kt_reports: list[dict[str, Any]] = []
  raw_gradle_files: list[tuple[str, bool, str]] = []
  seen: set[str] = set()

  for root in roots:
    if not os.path.exists(root):
      raise FileNotFoundError(f"Path does not exist: {root}")
    if os.path.isfile(root):
      _scan_file(root, seen, kt_reports, raw_gradle_files)
      continue
    for dirpath, dirnames, filenames in os.walk(root):
      dirnames[:] = sorted(
          d for d in dirnames if d not in (".git", ".gradle", "build", ".idea")
      )
      for fn in sorted(filenames):
        _scan_file(
            os.path.join(dirpath, fn), seen, kt_reports, raw_gradle_files
        )

  toml_aliases: list[str] = []
  for _, is_toml, txt in raw_gradle_files:
    if is_toml:
      toml_aliases.extend(_extract_toml_m2_aliases(txt))

  gradle_files = [
      {
          "file": path,
          "has_m2": _gradle_declares_m2(
              txt, is_toml=is_toml, extra_aliases=toml_aliases
          ),
      }
      for path, is_toml, txt in raw_gradle_files
  ]

  active = [r for r in kt_reports if r["tier"] > 0]
  blocked = [
      r
      for r in active
      if r["bridge_kept"]
      or (
          r["no_recipe_symbols"]
          and not r["has_wildcard"]
          and set(r["m2_symbols"]) <= _NO_RECIPE_ALLOWED_SYMBOLS
      )
  ]
  unblocked_m2 = [r for r in active if r not in blocked]

  non_mobile = sorted({
      p for r in kt_reports for p in r["non_mobile_platforms"]
  })
  has_theme = any(
      r["defines_m2_theme"] or r["calls_m3_theme"] for r in kt_reports
  )
  has_bridged_theme = any(
      r["defines_m2_theme"] and r["calls_m3_theme"] for r in kt_reports
  )
  has_m3_only_theme = not has_bridged_theme and any(
      r["calls_m3_theme"] and not r["defines_m2_theme"] for r in kt_reports
  )
  has_m2_only_theme = not has_bridged_theme and any(
      r["defines_m2_theme"] and not r["calls_m3_theme"] for r in kt_reports
  )
  has_unbridged_m2 = any(
      not r["bridge_kept"] and not r["defines_m2_theme"] for r in active
  )
  has_m3_consumer = any(
      (r["m3_imports"] or r["has_inline_m3"])
      and not r["calls_m3_theme"]
      and not r["defines_m2_theme"]
      and not r["bridge_kept"]
      for r in kt_reports
  )
  theme_mismatch = (has_m3_only_theme and has_unbridged_m2) or (
      has_m2_only_theme and has_m3_consumer
  )

  non_toml_module_dirs = [
      os.path.dirname(os.path.realpath(g["file"]))
      for g in gradle_files
      if not g["file"].endswith(".toml")
  ]
  blocked_module_dirs: set[str] = set()
  for r in blocked:
    mod_dir = _nearest_module_dir(
        os.path.realpath(r["file"]), non_toml_module_dirs
    )
    if mod_dir is not None:
      blocked_module_dirs.add(mod_dir)

  unblocked_m2_gradle = [
      g
      for g in gradle_files
      if g["has_m2"]
      and not g["file"].endswith(".toml")
      and (
          os.path.dirname(os.path.realpath(g["file"]))
          not in blocked_module_dirs
      )
  ]
  if unblocked_m2 or unblocked_m2_gradle:
    verdict = "FAIL"
  elif blocked:
    verdict = "BLOCKED"
  else:
    verdict = "PASS"

  legacy_icons_files = [
      r["file"] for r in kt_reports if r["uses_legacy_icons"]
  ]
  return {
      "files": kt_reports,
      "active_m2_files": active,
      "blocked_files": blocked,
      "gradle_files": gradle_files,
      "non_mobile_platforms": non_mobile,
      "legacy_icons_files": legacy_icons_files,
      "no_theme_in_scope": not has_theme and bool(active),
      "theme_mismatch": theme_mismatch,
      "final_verdict": verdict,
  }


def _print_report(report: dict[str, Any]) -> None:
  """Prints a concise human- and agent-readable triage report."""
  print(f"Final Verdict: {report['final_verdict']}")
  print(f"Kotlin files scanned: {len(report['files'])}")
  print(f"Active M2 files: {len(report['active_m2_files'])}")

  if report["non_mobile_platforms"]:
    print(
        "WARNING - Non-mobile Compose platforms detected: "
        + ", ".join(report["non_mobile_platforms"])
    )
  if report["no_theme_in_scope"]:
    print(
        "WARNING - No theme in scope: check the enclosing host theme before"
        " migrating leaf files."
    )
  if report["theme_mismatch"]:
    print(
        "WARNING - Silent Theme Mismatch: M2 and M3 themes or consumers"
        " coexist without a matching bridge; enforce both theme boundary"
        " directions."
    )
  if report["legacy_icons_files"]:
    print(
        "INFO - Unmaintained androidx.compose.material.icons.* imports"
        f" detected in {len(report['legacy_icons_files'])} file(s): flag for"
        " migration to Material Symbols vector drawables."
    )

  active = report["active_m2_files"]
  tiers = sorted({r["tier"] for r in active})
  refs: list[str] = []
  needs_tier1 = (
      1 in tiers
      or report["no_theme_in_scope"]
      or report["theme_mismatch"]
      or any(
          r["is_hybrid"]
          or r["uses_ripple"]
          or r["defines_m2_theme"]
          or "ContentAlpha" in r["m2_symbols"]
          or "LocalContentAlpha" in r["m2_symbols"]
          for r in active
      )
  )
  needs_tier2 = 2 in tiers or any(
      r["tier2_symbols"] or (set(r["m2_symbols"]) - _ALL_KNOWN_SYMBOLS)
      for r in active
  )
  if needs_tier1:
    refs.append("tier1-hybrid-and-theme-mismatch")
  if needs_tier2:
    refs.append("tier2-pure-m2-tokens-and-components")
  if 3 in tiers or any(r["defines_m2_theme"] for r in active):
    refs.append("tier3-structural-and-custom-themes")
  refs.append("verification-and-summary")
  print("Mandatory Next Step - Load references: " + ", ".join(refs))

  for r in active:
    flags = []
    if r["is_hybrid"]:
      flags.append("HYBRID")
    if r["bridge_kept"]:
      flags.append("THEME_BRIDGE_KEPT")
    if r["no_recipe_symbols"]:
      flags.append("BLOCKED:" + ",".join(r["no_recipe_symbols"]))
    if r["defines_m2_theme"]:
      flags.append("M2_THEME")
    suffix = f" [{' '.join(flags)}]" if flags else ""
    syms = ", ".join(r["m2_symbols"])
    print(f"  Tier {r['tier']}: {r['file']} ({syms}){suffix}")

  m2_gradle = [g["file"] for g in report["gradle_files"] if g["has_m2"]]
  if m2_gradle:
    print("Gradle files declaring Material 2: " + ", ".join(m2_gradle))


def main(argv: Sequence[str] | None = None) -> int:
  parser = argparse.ArgumentParser(
      description="Classify Jetpack Compose Material 2 usage for M3 migration."
  )
  parser.add_argument("paths", nargs="+", help="Module or source directories.")
  args = parser.parse_args(argv)
  try:
    report = scan_directories(args.paths)
  except FileNotFoundError as exc:
    print(f"ERROR: {exc}", file=sys.stderr)
    return 2
  _print_report(report)
  return 0


if __name__ == "__main__":
  sys.exit(main())
