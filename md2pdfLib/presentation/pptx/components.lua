-- Turn a deck's component divs and slide attributes into markers that finalize_deck.py reads;
-- see docs/deck-components.md#adding-a-component.

local parts = dofile(pandoc.path.join({
  pandoc.path.directory(PANDOC_SCRIPT_FILE), "..", "..", "common", "filters", "slide-parts.lua",
}))

local KINDS = {}
for name in ([[
  area band cards chart chip corrections dialog dots flow hero lanes path photo plugs points row
  scatter source spec stats table wall
]]):gmatch("%a+") do KINDS[name] = true end

local SLIDE_KEYS = { alt = 1, figure = 1, focus = 1, layout = 1, line = 1, picture = 1, tone = 1 }
-- Pandoc itself reads these from a slide's heading.
local PANDOC_KEYS = { ["background-image"] = 1 }
local PANDOC_CLASSES = { incremental = 1, nonincremental = 1, unlisted = 1, unnumbered = 1 }

local function fail(where, message)
  error("components.lua: " .. where .. ": " .. message, 0)
end

local function attributes(el)
  local attrs = {}
  for key, value in pairs(el.attributes) do attrs[key] = value end
  return attrs
end

local function merged(outer, inner)
  local out = {}
  for key, value in pairs(outer or {}) do out[key] = value end
  for key, value in pairs(inner) do out[key] = value end
  return out
end

-- Text runs, each with its style, its link and the classes and attributes of the spans around it.
local function text_runs(where, inlines, images)
  local runs, spans = pandoc.List(), 0
  local function add(text, style)
    local last = runs[#runs]
    if last and last.style == style then last.text = last.text .. text
    elseif text ~= "" then runs:insert({ text = text, style = style })
    end
  end
  local function walk(list, style)
    for _, el in ipairs(list) do
      local tag = el.t
      if tag == "Str" then add(el.text, style)
      elseif tag == "Space" or tag == "SoftBreak" then add(" ", style)
      elseif tag == "LineBreak" then add("\n", style)
      elseif tag == "Strong" then walk(el.content, style.bold and style or merged(style, { bold = true }))
      elseif tag == "Emph" then walk(el.content, merged(style, { italic = true }))
      elseif tag == "Strikeout" then walk(el.content, merged(style, { strike = true }))
      elseif tag == "Code" then add(el.text, merged(style, { code = true }))
      elseif tag == "Link" then walk(el.content, merged(style, { link = el.target }))
      elseif tag == "Quoted" then
        local single = el.quotetype == "SingleQuote"
        add(single and "‘" or "“", style); walk(el.content, style); add(single and "’" or "”", style)
      elseif tag == "Span" then
        if not style.span then spans = spans + 1 end
        walk(el.content, merged(style, {
          span = style.span or spans,
          marks = pandoc.List(style.marks or {}) .. el.classes,
          attrs = merged(style.attrs, attributes(el)),
        }))
      elseif tag == "Image" and images then images:insert(el)
      elseif tag == "Image" then fail(where, "a picture stands on a line of its own")
      elseif tag == "Note" then fail(where, "a footnote has no place on a slide")
      elseif el.content then walk(el.content, style)
      else add(pandoc.utils.stringify(el), style)
      end
    end
  end
  walk(inlines, {})
  return runs:map(function(run)
    local out = merged(run.style, { text = run.text })
    return out
  end)
end

local function image_block(where, image, caption)
  return {
    type = "image",
    path = image.src,
    alt = pandoc.utils.stringify(image.caption),
    title = image.title,
    caption = text_runs(where, caption or image.caption),
    marks = image.classes,
    attrs = attributes(image),
  }
end

local function item(where, blocks)
  if #blocks == 0 then return { runs = {} } end
  if #blocks ~= 1 or not (blocks[1].t == "Plain" or blocks[1].t == "Para") then
    fail(where, "an item is one paragraph")
  end
  local images = pandoc.List()
  local runs = text_runs(where, blocks[1].content, images)
  return { runs = runs, images = images:map(function(el) return image_block(where, el) end) }
end

local function table_block(where, el)
  if #el.caption.long > 0 then
    fail(where, "a table has no caption here; use title= on a chart, or ::: source")
  end
  local simple = pandoc.utils.to_simple_table(el)
  local function cells(row)
    return pandoc.List(row):map(function(cell) return item(where, cell) end)
  end
  return { type = "table", header = cells(simple.headers), rows = pandoc.List(simple.rows):map(cells) }
end

local function only_images(inlines)
  local images = pandoc.List()
  for _, el in ipairs(inlines) do
    if el.t == "Image" then images:insert(el)
    elseif el.t ~= "Space" and el.t ~= "SoftBreak" and el.t ~= "LineBreak" then return nil
    end
  end
  return #images > 0 and images or nil
end

local to_spec

local function content(where, blocks)
  local out = pandoc.List()
  for _, el in ipairs(blocks) do
    if el.t == "BulletList" or el.t == "OrderedList" then
      local items = pandoc.List(el.content):map(function(b) return item(where, b) end)
      out:insert({ type = "list", ordered = el.t == "OrderedList", items = items })
    elseif el.t == "Table" then out:insert(table_block(where, el))
    elseif el.t == "Header" then
      out:insert({ type = "heading", level = el.level, runs = text_runs(where, el.content) })
    elseif el.t == "Figure" then
      local inner = el.content[1] and el.content[1].content
      local images = inner and only_images(inner)
      if not images then fail(where, "a figure holds one picture") end
      out:insert(image_block(where, images[1], pandoc.utils.blocks_to_inlines(el.caption.long)))
    elseif el.t == "Para" or el.t == "Plain" then
      local images = only_images(el.content)
      if images then
        out:extend(images:map(function(image) return image_block(where, image) end))
      else
        out:insert({ type = "text", runs = text_runs(where, el.content) })
      end
    elseif el.t == "Div" then
      out:insert(to_spec(el) or fail(where, "holds an unknown component"))
    elseif el.t ~= "RawBlock" then fail(where, "cannot hold a " .. el.t)
    end
  end
  return out
end

function to_spec(div)
  local kind = div.classes[1]
  if not KINDS[kind] then return nil end
  local marks = pandoc.List(div.classes)
  marks:remove(1)
  return {
    type = "component",
    kind = kind,
    marks = marks,
    attrs = attributes(div),
    content = content("::: " .. kind, div.content),
  }
end

local ESCAPES = { ["&"] = "&amp;", ["<"] = "&lt;", [">"] = "&gt;", ['"'] = "&quot;" }

local function marker(spec)
  local json = pandoc.json.encode(spec):gsub('[&<>"]', ESCAPES)
  return pandoc.RawBlock("openxml",
    '<p:sp><p:nvSpPr><p:cNvPr id="9700" name="Brand Component Marker" descr="' .. json
    .. '"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr/></p:sp>')
end

-- A section slide has no content area, so the title carries its slide's attributes as a comment,
-- and its identifier, which is how a link in a component finds the slide.
local function slide_marker(header)
  local attrs, where = {}, "slide '" .. pandoc.utils.stringify(header) .. "'"
  for key, value in pairs(attributes(header)) do
    if header.level > 2 then
      fail(where, "only a slide's own heading takes attributes, not " .. key)
    elseif SLIDE_KEYS[key] then attrs[key] = value
    elseif not PANDOC_KEYS[key] then fail(where, "unknown attribute " .. key)
    end
  end
  for _, class in ipairs(header.classes) do
    if not PANDOC_CLASSES[class] then fail(where, "unknown class ." .. class) end
  end
  if header.level > 2 or (header.identifier == "" and not next(attrs)) then return nil end
  attrs.id = header.identifier
  -- An XML comment must not hold two hyphens in a row.
  local json = pandoc.json.encode(attrs):gsub("%-", "\\u002d")
  header.content:insert(pandoc.RawInline("openxml", "<!--Brand Slide " .. json .. "-->"))
  return header, false
end

-- A source under a section would get a slide of its own.
local function check_sections(doc)
  local section, body = nil, pandoc.List()
  local function finish()
    if section and parts.lonely_source(body) then
      fail("section '" .. pandoc.utils.stringify(section) .. "'", "::: source belongs on a slide")
    end
    section, body = nil, pandoc.List()
  end
  for _, el in ipairs(doc.blocks) do
    if el.t == "HorizontalRule" or (el.t == "Header" and el.level <= 2) then
      finish()
      if el.t == "Header" and el.level == 1 then section = el end
    else
      body:insert(el)
    end
  end
  finish()
end

return {
  { Pandoc = check_sections },
  {
    -- Top down, so a row meets its children before they become markers.
    traverse = "topdown",
    Header = slide_marker,
    Div = function(div)
      local spec = to_spec(div)
      if spec then return marker(spec), false end
    end,
    -- Pandoc would drop the film and keep its still.
    Image = function(image)
      if image.attributes.film then fail(image.src, "film= needs a ::: photo around the picture") end
    end,
  },
}
