-- Turn a deck's component divs into markers components.py draws; see docs/deck-components.md#how-it-works.

local LISTS = { cards = true, stats = true, flow = true }
local TABLES = { chart = true, table = true }

local function fail(div, message)
  error("components.lua: ::: " .. div.classes[1] .. ": " .. message, 0)
end

local function text_runs(inlines)
  local runs = pandoc.List()
  local function add(text, bold, code)
    local last = runs[#runs]
    if last and last.bold == bold and last.code == code then
      last.text = last.text .. text
    else
      runs:insert({ text = text, bold = bold, code = code })
    end
  end
  local function walk(list, bold)
    for _, el in ipairs(list) do
      if el.t == "Strong" then walk(el.content, true)
      elseif el.t == "Code" then add(el.text, bold, true)
      elseif el.t == "Quoted" then
        add("“", bold); walk(el.content, bold); add("”", bold)
      elseif el.t == "Space" or el.t == "SoftBreak" or el.t == "LineBreak" then add(" ", bold)
      elseif el.content then walk(el.content, bold)
      else add(pandoc.utils.stringify(el), bold)
      end
    end
  end
  walk(inlines)
  return runs
end

local function attributes(el)
  local attrs = {}
  for key, value in pairs(el.attributes) do attrs[key] = value end
  return attrs
end

-- `**Head** text`, or `[**Head**]{.tone span=2} text`.
local function list_item(div, blocks)
  if #blocks ~= 1 or not blocks[1].content then fail(div, "an item is one paragraph") end
  local inlines = blocks[1].content
  local item = {}
  local first = inlines[1]
  if first and (first.t == "Strong" or first.t == "Span") then
    item.head = pandoc.utils.stringify(first)
    if first.t == "Span" then
      item.tone = first.classes[1]
      item.span = first.attributes.span
    end
    inlines:remove(1)
    if inlines[1] and (inlines[1].t == "Space" or inlines[1].t == "SoftBreak") then
      inlines:remove(1)
    end
  end
  item.body = text_runs(inlines)
  return item
end

local function list_spec(div)
  local list = div.content[1]
  if #div.content ~= 1 or (list.t ~= "BulletList" and list.t ~= "OrderedList") then
    fail(div, "holds exactly one list")
  end
  local items = pandoc.List()
  for _, blocks in ipairs(list.content) do items:insert(list_item(div, blocks)) end
  return { items = items }
end

local function table_spec(div)
  if #div.content ~= 1 or div.content[1].t ~= "Table" then fail(div, "holds exactly one table") end
  local simple = pandoc.utils.to_simple_table(div.content[1])
  local function cells(row)
    return row:map(function(cell) return pandoc.utils.stringify(cell) end)
  end
  return { header = cells(pandoc.List(simple.headers)),
           rows = pandoc.List(simple.rows):map(function(r) return cells(pandoc.List(r)) end) }
end

local to_spec

local function row_spec(div)
  local children = pandoc.List()
  for _, child in ipairs(div.content) do
    local spec = child.t == "Div" and to_spec(child)
    if not spec or spec.kind == "source" then fail(div, "holds only components") end
    children:insert(spec)
  end
  return { children = children }
end

function to_spec(div)
  local kind = div.classes[1]
  local spec
  if LISTS[kind] then spec = list_spec(div)
  elseif TABLES[kind] then spec = table_spec(div)
  elseif kind == "row" then spec = row_spec(div)
  elseif kind == "source" then spec = { body = text_runs(pandoc.utils.blocks_to_inlines(div.content)) }
  else return nil
  end
  spec.kind = kind
  spec.attrs = attributes(div)
  return spec
end

local ESCAPES = { ["&"] = "&amp;", ["<"] = "&lt;", [">"] = "&gt;", ['"'] = "&quot;" }

local function marker(spec)
  local json = pandoc.json.encode(spec):gsub('[&<>"]', ESCAPES)
  return pandoc.RawBlock("openxml",
    '<p:sp><p:nvSpPr><p:cNvPr id="9700" name="Brand Component Marker" descr="' .. json
    .. '"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr/></p:sp>')
end

return {
  {
    -- Top down, so a row meets its children before they become markers.
    traverse = "topdown",
    Div = function(div)
      local spec = to_spec(div)
      if spec then return marker(spec), false end
    end,
  },
}
