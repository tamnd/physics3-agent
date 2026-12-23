-- The pandoc filter of phb. One Markdown source (the output of phb/md.py and phb/book.py) serves LaTeX and EPUB.
--   Header level 1, attribute num   LaTeX: \phbchapter{num}{title}{id}; with no num, \phbintro{title}{id}
--   Header level 2                  LaTeX: \phbsection{num}{title}{id}; .unnumbered gives no number
--   Header level 3                  LaTeX: \phbsubsection{title}{id}
--   Header level 4                  LaTeX: \phbparagraph{title}{id}
--   Table right after a Header      LaTeX: \phbheadtable, then the table: its first row stays with the heading
--   Div  latex-env=NAME             LaTeX: \begin{NAME} ... \end{NAME}, after the label of the Div
--   Div  .box title=T               a box (pitfall, check, note, ...): LaTeX \begin{NAME}{T}; EPUB a title line
--   Div  .phbfig num word pdf svg width alt   a figure: LaTeX \phbfig[width]{pdf}{num}{caption}{id}; EPUB the SVG
--   Div  .algorithm                 pseudocode; each line is a paragraph that starts with Span .ln (number, depth)
--   Span latex-cmd=NAME             LaTeX: \NAME{...}; EPUB: the head of a statement in bold
--   Span #id latex-cmd=phbtblhead   the number of a table, in its caption: LaTeX \phbtblhead{id}{...}; EPUB: bold
--   Link .pageref to #id            LaTeX: \phbseeref{id}{text}, the text and the page; EPUB: the link
--   Math with \tag{n}               EPUB: the tag leaves the MathML and follows the display as "(n)"
-- In EPUB a heading with a number gets the number in front of its text.

local is_latex = FORMAT:match("latex") ~= nil
local LINES_KEPT = 16   -- a listing of at most this many lines stays on one page; tests check it equals phb/codestyle.py

-- the shared helpers of filters/blocks.lua, from the folder of this filter
package.path = ((PANDOC_SCRIPT_FILE or ""):match("^(.*[/\\])") or "./") .. "?.lua;" .. package.path
local blocks_inlines = require("blocks").blocks_inlines

local function has(el, c)
  for _, x in ipairs(el.classes or {}) do if x == c then return true end end
  return false
end

local function latex_inlines(inl)
  local doc = pandoc.Pandoc({ pandoc.Plain(inl) })
  local s = pandoc.write(doc, "latex")
  return (s:gsub("%s+$", ""))
end

local function pdf_text(inl)
  local sym = { ell = "ℓ", infty = "∞", mathbb = "", mathrm = "", alpha = "α", beta = "β", gamma = "γ",
                lambda = "λ", mu = "μ", pi = "π", sigma = "σ", chi = "χ", zeta = "ζ", Gamma = "Γ" }
  local t = pandoc.utils.stringify(inl)
  t = t:gsub("\\(%a+)", function(w) return sym[w] or w end):gsub("[{}_^\\]", "")
  return t
end

function Header(el)
  if is_latex and has(el, "html-only") then return {} end
  local num = el.attributes["num"]
  if not is_latex then
    el.classes = el.classes:filter(function(c) return c ~= "html-only" end)
    if num then
      el.attributes["num"] = nil
      local inl = { pandoc.Str(num), pandoc.Space() }
      for _, x in ipairs(el.content) do table.insert(inl, x) end
      el.content = inl
    end
    return el
  end
  local title = latex_inlines(el.content)
  if title:find("\\%(") then
    -- mathematics in a heading: the bookmarks get plain text
    title = "\\texorpdfstring{" .. title .. "}{" .. pdf_text(el.content) .. "}"
  end
  local id = el.identifier
  if el.level == 1 then
    if num then
      return pandoc.RawBlock("latex", "\\phbchapter{" .. num .. "}{" .. title .. "}{" .. id .. "}")
    end
    return pandoc.RawBlock("latex", "\\phbintro{" .. title .. "}{" .. id .. "}")
  elseif el.level == 2 then
    return pandoc.RawBlock("latex", "\\phbsection{" .. (num or "") .. "}{" .. title .. "}{" .. id .. "}")
  elseif el.level == 3 then
    return pandoc.RawBlock("latex", "\\phbsubsection{" .. title .. "}{" .. id .. "}")
  end
  return pandoc.RawBlock("latex", "\\phbparagraph{" .. title .. "}{" .. id .. "}")
end

-- A table that is the next block after a heading of level 2 to 4 gets \phbheadtable in front of it, so that the PDF
-- keeps the heading, the head of the table and its first row on one page (tex/physics3.sty). pandoc runs this filter
-- after Header and Div, so a heading is a RawBlock here, and an empty RawBlock is a Div with no label.
function Blocks(blocks)
  if not is_latex then return nil end
  local out, after = pandoc.Blocks({}), false
  for _, b in ipairs(blocks) do
    if b.t == "Table" and after then out:insert(pandoc.RawBlock("latex", "\\phbheadtable")) end
    if b.t == "RawBlock" then
      if b.text ~= "" then
        after = b.text:match("^\\phbsection{") or b.text:match("^\\phbsubsection{") or b.text:match("^\\phbparagraph{")
      end
    else
      after = false
    end
    out:insert(b)
  end
  return out
end

local function md_inlines(text)
  if not text or text == "" then return {} end
  return blocks_inlines(pandoc.read(text, "markdown-auto_identifiers").blocks)
end

local function figure(el)
  local num, cap, word = el.attributes["num"], blocks_inlines(el.content), el.attributes["word"] or ""
  local width = el.attributes["width"] or "0.8"
  if is_latex then
    return pandoc.RawBlock("latex", "\\phbfig[" .. width .. "]{" .. el.attributes["pdf"] .. "}{" .. num .. "}{" ..
      latex_inlines(cap) .. "}{" .. el.identifier .. "}")
  end
  local inl = { pandoc.Strong({ pandoc.Str(word), pandoc.Space(), pandoc.Str(num .. ".") }), pandoc.Space() }
  for _, x in ipairs(cap) do table.insert(inl, x) end
  local pct = tostring(math.floor(tonumber(width) * 100 + 0.5)) .. "%"
  local alt = el.attributes["alt"]                  -- the alt text of md.py: alt= on the block, or of the program
  if not alt or alt == "" then alt = word .. " " .. num end
  local img = pandoc.Image({ pandoc.Str(alt) }, el.attributes["svg"], "", { style = "width: " .. pct })
  return pandoc.Div({ pandoc.Para({ img }), pandoc.Div({ pandoc.Para(inl) }, { class = "caption" }) },
    { id = el.identifier, class = "figure" })
end

local function algorithm(el)
  local out = {}
  for _, b in ipairs(el.content) do
    local c = (b.t == "Para" or b.t == "Plain") and b.content or nil
    if c and #c > 0 and c[1].t == "Span" and has(c[1], "ln") then
      local num = pandoc.utils.stringify(c[1].content)
      local depth = tonumber(c[1].attributes["depth"]) or 0
      local rest = {}
      for i = 2, #c do table.insert(rest, c[i]) end
      if is_latex then
        table.insert(out, pandoc.RawBlock("latex", "\\phbpli{" .. num .. "}{" .. depth .. "}{" ..
          latex_inlines(rest) .. "}"))
      else
        local inl = { pandoc.Span({ pandoc.Str(num) }, { class = "ln" }) }
        for _, x in ipairs(rest) do table.insert(inl, x) end
        table.insert(out, pandoc.Div({ pandoc.Plain(inl) },
          { class = "algline", style = "padding-left: " .. (2.2 + 1.4 * depth) .. "em" }))
      end
    else
      table.insert(out, b)
    end
  end
  if is_latex then
    table.insert(out, 1, pandoc.RawBlock("latex", "\\begin{phbalgo}"))
    table.insert(out, pandoc.RawBlock("latex", "\\end{phbalgo}"))
    return out
  end
  return pandoc.Div(out, { class = "algorithm" })
end

-- the anchor of a Div, as an empty block when it has none, so that a list of blocks keeps no hole
local function label(el)
  if el.identifier == "" then return pandoc.RawBlock("latex", "") end
  return pandoc.RawBlock("latex", "\\phantomsection\\label{" .. el.identifier .. "}")
end

function Div(el)
  if is_latex and has(el, "html-only") then return {} end
  if has(el, "phbfig") then return figure(el) end
  if has(el, "algorithm") then return algorithm(el) end
  local env = el.attributes["latex-env"]
  if has(el, "box") then
    local title = md_inlines(el.attributes["title"])
    if is_latex then
      local out = { label(el), pandoc.RawBlock("latex", "\\begin{" .. env .. "}{" .. latex_inlines(title) .. "}") }
      for _, b in ipairs(el.content) do table.insert(out, b) end
      table.insert(out, pandoc.RawBlock("latex", "\\end{" .. env .. "}"))
      return out
    end
    el.attributes["latex-env"] = nil
    el.attributes["title"] = nil
    table.insert(el.content, 1, pandoc.Div({ pandoc.Plain(title) }, { class = "boxtitle" }))
    return el
  end
  if is_latex and env then
    local out = { label(el), pandoc.RawBlock("latex", "\\begin{" .. env .. "}") }
    for _, b in ipairs(el.content) do table.insert(out, b) end
    table.insert(out, pandoc.RawBlock("latex", "\\end{" .. env .. "}"))
    return out
  end
  if not is_latex then
    el.attributes["latex-env"] = nil
    return el
  end
end

function Span(el)
  if is_latex and has(el, "html-only") then return {} end
  local cmd = el.attributes["latex-cmd"]
  if cmd == "phbtblhead" then
    if not is_latex then return pandoc.Span({ pandoc.Strong(el.content) }, pandoc.Attr(el.identifier)) end
    cmd = cmd .. "{" .. el.identifier .. "}"
  end
  if is_latex and cmd then
    local out = { pandoc.RawInline("latex", "\\" .. cmd .. "{") }
    for _, x in ipairs(el.content) do table.insert(out, x) end
    table.insert(out, pandoc.RawInline("latex", "}"))
    return out
  end
  if is_latex and #el.content == 0 and el.identifier ~= "" then
    return { pandoc.RawInline("latex", "\\phantomsection\\label{" .. el.identifier .. "}") }
  end
  if not is_latex then
    el.attributes["latex-cmd"] = nil
    if cmd == "phbsthead" then return pandoc.Strong(el.content) end
    if cmd == "phbalcm" then table.insert(el.content, 1, pandoc.Str("▷ ")) end
    return el
  end
end

function Link(el)
  if not has(el, "pageref") then return nil end
  if not is_latex then
    el.classes = el.classes:filter(function(c) return c ~= "pageref" end)
    return el
  end
  local id = el.target:gsub("^#", "")
  local out = { pandoc.RawInline("latex", "\\phbseeref{" .. id .. "}{") }
  for _, x in ipairs(el.content) do table.insert(out, x) end
  table.insert(out, pandoc.RawInline("latex", "}"))
  return out
end

function Math(el)
  if is_latex or el.mathtype ~= "DisplayMath" then return nil end
  local body, tag = el.text:match("^(.-)\\tag{([^{}]*)}%s*$")
  if not tag then return nil end
  return { pandoc.Math("DisplayMath", body), pandoc.Span({ pandoc.Str("(" .. tag .. ")") }, { class = "eqno" }) }
end

function CodeBlock(el)
  if is_latex and has(el, "plain") then
    local t = el.text:gsub("[\\{}]", { ["\\"] = "\\textbackslash{}", ["{"] = "\\{", ["}"] = "\\}" })
    return pandoc.RawBlock("latex", "\\begin{phbverbatim}\n" .. t .. "\n\\end{phbverbatim}")
  end
  -- a short listing stays on one page (phb/codestyle.py LINES_KEPT, \phbcodekeep in tex/physics3.sty)
  if is_latex then
    local _, n = el.text:gsub("\n", "")
    if n + 1 <= LINES_KEPT then return { pandoc.RawBlock("latex", "\\phbcodekeep"), el } end
  end
end
