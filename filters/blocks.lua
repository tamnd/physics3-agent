-- The helpers that the two pandoc filters share: filters/phb.lua (LaTeX, EPUB) and filters/site.lua (the web reader).
-- Each filter loads this file with require("blocks"), from the folder of the filter.
--
--   blocks_inlines(blocks)   the inlines of the first paragraph of the blocks, as the caption of a figure or the
--                            title of a box; a text that pandoc read as an ordered list keeps its marker

local M = {}

-- A text that starts with "(a) " or "1. " is read as an ordered list. Give back the marker as text, followed by the
-- inlines of the first item.
function M.list_marker(start, style, delim)
  local m = tostring(start)
  if style == "LowerAlpha" or style == "UpperAlpha" then
    m = string.char(string.byte(style == "LowerAlpha" and "a" or "A") + start - 1)
  elseif style == "LowerRoman" or style == "UpperRoman" then
    local romans = { "i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x" }
    m = romans[start] or tostring(start)
    if style == "UpperRoman" then m = m:upper() end
  end
  if delim == "TwoParens" then return "(" .. m .. ")" end
  if delim == "OneParen" then return m .. ")" end
  return m .. "."
end

function M.blocks_inlines(blocks)
  for _, b in ipairs(blocks) do
    if b.t == "Para" or b.t == "Plain" then return b.content end
    if b.t == "OrderedList" and #b.content > 0 then
      local a = b.listAttributes
      local inl = { pandoc.Str(M.list_marker(a.start, a.style, a.delimiter)), pandoc.Space() }
      for _, x in ipairs(M.blocks_inlines(b.content[1])) do table.insert(inl, x) end
      return inl
    end
  end
  return {}
end

return M
