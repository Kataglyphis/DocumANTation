-- What the filters of the slides, for LaTeX and for PowerPoint, all need to know about their Markdown.

local M = {}

-- TEXT as LaTeX that prints every character of it, but a formula such as $x^2$ as a formula.
function M.latex(text)
  local before, formula, after = text:match("^(.-)%$(%S[^$]*)%$(.*)$")
  if formula and not formula:find("%s$") and not after:find("^%d") then
    return M.latex(before) .. "\\(" .. formula .. "\\)" .. M.latex(after)
  end
  local out = pandoc.write(pandoc.Pandoc({ pandoc.Plain({ pandoc.Str(text) }) }), "latex-smart")
  -- The fonts turn a plain " into a closing quote.
  return (out:gsub('"', "\\textquotedbl{}"))
end

function M.is_div(el, class) return el.t == "Div" and el.classes:includes(class) end

-- Whether BLOCKS, which stand under a section's heading, hold nothing but a source and notes.
-- Pandoc would give them a slide of their own.
function M.lonely_source(blocks)
  local sources = blocks:filter(function(el) return M.is_div(el, "source") end)
  local notes = blocks:filter(function(el) return M.is_div(el, "notes") end)
  return #sources > 0 and #sources + #notes == #blocks
end

-- Speaker notes as one LaTeX paragraph.
function M.note(div)
  local inlines = pandoc.utils.blocks_to_inlines(div.content, { pandoc.Space() })
  return M.latex(pandoc.utils.stringify(inlines))
end

-- Beamer's \note is a speaker note and it knows no warning, so slides use its three blocks.
M.BLOCKS = {
  note = "block", block = "block", warning = "alertblock", important = "alertblock",
  alertblock = "alertblock", tip = "exampleblock", example = "exampleblock",
  examples = "exampleblock", exampleblock = "exampleblock",
}
M.THEOREMS = { definition = true, theorem = true, lemma = true, corollary = true, proof = true }

local NAMED = { note = true, warning = true, tip = true, important = true, example = true }

-- The head of a panel on a slide, "" without one.
function M.panel_title(div)
  local class = div.classes[1]
  return div.attributes.title or (NAMED[class] and class:sub(1, 1):upper() .. class:sub(2)) or ""
end

-- The tabs of a tab set.
function M.tabs(div)
  return div.content:filter(function(el) return el.t == "Div" and el.classes:includes("tab") end)
end

-- The columns of a div.
function M.columns(div)
  return div.content:filter(function(el)
    return el.t == "Div" and el.classes:includes("column")
  end)
end

local GAP = 0.04

-- The share of each column: "30%" or "0.3" as written, else an equal part of the slide. Widths that
-- leave no gap between the columns shrink together.
function M.column_shares(columns)
  local room, total = 1 - GAP * (#columns - 1), 0
  local shares = columns:map(function(column)
    local width = column.attributes.width or ""
    local percent = tonumber(width:match("^([%d.]+)%%$"))
    local share = percent and percent / 100 or tonumber(width) or room / #columns
    total = total + share
    return share
  end)
  local scale = math.min(1, room / total)
  return shares:map(function(share) return share * scale end)
end

-- The path of picture NAME, beside the slides or from the repository's root, and the open file.
function M.find_picture(name)
  local beside = pandoc.path.join({ pandoc.path.directory(PANDOC_STATE.input_files[1] or "."), name })
  for _, path in ipairs({ beside, name }) do
    local file = name ~= "" and io.open(path, "rb")
    if file then return path, file end
  end
end

return M
