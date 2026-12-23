-- Slide attributes, sources and tables for the beamer theme "brand", in the Markdown that
-- presentation/pptx/components.lua reads too; see docs/build-pipeline.md#beamer-slides.

local SECTION_TONES = { accent = true, deep = true, night = true }
local TONES = { white = true, soft = true, accent = true, deep = true, night = true }
local SECTION_KEYS = { alt = true, focus = true, line = true, picture = true, tone = true }
local COVER_KEYS = { "alt", "box", "focus", "tag", "text" }

local function fail(where, message)
  error("slides.lua: " .. where .. ": " .. message, 0)
end

local function names(set)
  local out = pandoc.List()
  for name in pairs(set) do out:insert(name) end
  out:sort()
  return table.concat(out, ", ")
end

local function latex(text)
  return pandoc.write(pandoc.Pandoc({ pandoc.Plain({ pandoc.Str(text) }) }), "latex")
end

-- COUNT comma-separated shares from 0 to 1.
local function shares(where, key, text, count)
  local seen = 0
  for part in (text .. ","):gmatch("([^,]*),") do
    local value = tonumber(part)
    if not value or value < 0 or value > 1 then seen = -1 break end
    seen = seen + 1
  end
  if seen ~= count then
    fail(where, key .. '="' .. text .. '" needs ' .. count .. " shares from 0 to 1")
  end
  return text
end

-- A picture lies beside the slides or is named from the repository's root.
local function picture(where, name)
  local beside = pandoc.path.join({ pandoc.path.directory(PANDOC_STATE.input_files[1] or "."), name })
  for _, path in ipairs({ beside, name }) do
    local file = io.open(path, "rb")
    if file then file:close() return path end
  end
  fail(where, "no picture " .. name .. " beside the slides or in the repository")
end

local function options(pairs_)
  return table.concat(pairs_:map(function(p) return p[1] .. "={" .. p[2] .. "}" end), ", ")
end

local function section_style(header, number)
  local where, keys = "section '" .. pandoc.utils.stringify(header) .. "'", pandoc.List()
  for key, value in pairs(header.attributes) do
    if key == "figure" then fail(where, "figure= is a PowerPoint drawing; use picture=") end
    if not SECTION_KEYS[key] then
      fail(where, "unknown attribute " .. key .. "; a section takes " .. names(SECTION_KEYS))
    end
    if key == "tone" and not SECTION_TONES[value] then
      fail(where, "a section slide is " .. names(SECTION_TONES) .. ", not " .. value)
    end
    if key == "picture" then value = picture(where, value)
    elseif key == "focus" then value = shares(where, key, value, 2)
    elseif key == "line" or key == "alt" then value = latex(value) end
    keys:insert({ key, value })
  end
  header.attributes = {}
  if #keys == 0 then return nil end
  return "\\sectionstyle{" .. number .. "}{" .. options(keys) .. "}"
end

local function add_option(header, option)
  local before = header.attributes.frameoptions
  header.attributes.frameoptions = before and before .. "," .. option or option
end

-- Turns the attributes into beamer frame options; true for a closing slide.
local function frame_style(header)
  local attrs = header.attributes
  local where = "slide '" .. pandoc.utils.stringify(header) .. "'"
  for key in pairs(attrs) do
    if key ~= "tone" and key ~= "layout" and key ~= "frameoptions" then
      fail(where, "unknown attribute " .. key .. "; a slide takes layout, tone")
    end
  end
  local closing = attrs.layout == "closing"
  if attrs.layout and not closing then fail(where, "layout=" .. attrs.layout .. " is unknown") end
  local tone = attrs.tone or (closing and "night")
  if tone and not TONES[tone] then
    fail(where, "tone=" .. tone .. " is unknown; use " .. names(TONES))
  end
  if closing and tone ~= "night" and tone ~= "deep" then
    fail(where, "layout=closing needs tone=night or tone=deep")
  end
  if tone then add_option(header, "tone=" .. tone) end
  if closing then add_option(header, "closing") end
  attrs.tone, attrs.layout = nil, nil
  return closing
end

local function cover(meta)
  if not meta.cover then return nil end
  local function text(key) return pandoc.utils.stringify(meta[key]) end
  local keys = pandoc.List({ { "file", picture("cover", text("cover")) } })
  for _, key in ipairs(COVER_KEYS) do
    if meta["cover-" .. key] then
      local name, value = "cover-" .. key, text("cover-" .. key)
      if key == "focus" then value = shares("metadata", name, value, 2)
      elseif key == "box" then value = shares("metadata", name, value, 4)
      elseif key == "text" and value ~= "left" and value ~= "right" then
        fail("metadata", "cover-text: " .. value .. " is unknown; use left or right")
      elseif key == "tag" or key == "alt" then value = latex(value) end
      keys:insert({ key, value })
    end
  end
  return "\\cover{" .. options(keys) .. "}"
end

-- The largest code that leaves room for the rest of the slide, as presentation/pptx/style_code.py
-- picks it; heights in points of a slide that is 405 high.
local CODE_ROOM, CODE_WIDTH, CODE_BOX, TEXT_LINE = 270, 613, 40, 26

local function text_lines(el)
  if el.content and (el.t == "BulletList" or el.t == "OrderedList") then
    local lines = 0
    for _, item in ipairs(el.content) do
      for _, block in ipairs(item) do lines = lines + text_lines(block) end
    end
    return lines
  end
  return math.ceil((utf8.len(pandoc.utils.stringify(el)) or 0) / 70)
end

local function code_size(slide)
  local others, code = 0, pandoc.List()
  for _, el in ipairs(slide) do
    if el.t == "CodeBlock" then code:insert(el) else others = others + text_lines(el) * TEXT_LINE end
  end
  if #code == 0 then return nil end
  for size = 14, 8, -1 do
    local columns, height = CODE_WIDTH / (size * 0.525), others
    for _, block in ipairs(code) do
      height = height + CODE_BOX + (block.attributes.title and 20 or 0)
      for line in (block.text .. "\n"):gmatch("([^\n]*)\n") do
        height = height + size * 1.2 * math.max(1, math.ceil((utf8.len(line) or #line) / columns))
      end
    end
    if height <= CODE_ROOM then return size end
  end
  return 8
end

local function style_slides(doc)
  local blocks, setup, sections = pandoc.List(), pandoc.List(), 0
  local header, body, closing = nil, pandoc.List(), false
  -- Puts the slide read last into the deck.
  local function finish()
    if closing then
      body:insert(1, pandoc.RawBlock("latex", "\\begin{closinglinks}"))
      body:insert(pandoc.RawBlock("latex", "\\end{closinglinks}"))
    end
    local size = code_size(body)
    if size and header and header.level == 2 then add_option(header, "code=" .. size) end
    if header then blocks:insert(header) end
    blocks:extend(body)
    header, body, closing = nil, pandoc.List(), false
  end
  for _, el in ipairs(doc.blocks) do
    if el.t == "Header" and el.level <= 2 then
      finish()
      header = el
      if el.level == 1 and not el.classes:includes("unnumbered") then
        sections = sections + 1
        setup:insert(section_style(el, sections))
      elseif el.level == 2 then
        closing = frame_style(el)
      end
    else
      if el.t == "HorizontalRule" then finish() end
      body:insert(el)
    end
  end
  finish()
  setup:insert(cover(doc.meta))
  if #setup > 0 then
    doc.meta["slide-setup"] = pandoc.MetaBlocks({ pandoc.RawBlock("latex", table.concat(setup, "\n")) })
  end
  doc.blocks = blocks
  return doc
end

-- The line at a slide's foot.
local function source(div)
  if not div.classes:includes("source") then return nil end
  local line = pandoc.utils.blocks_to_inlines(div.content, { pandoc.Space() })
  line:insert(1, pandoc.RawInline("latex", "\\slidesource{"))
  line:insert(pandoc.RawInline("latex", "}"))
  return pandoc.Plain(line)
end

-- Tables ------------------------------------------------------------------------------------------

local function on_first_inlines(cell, change)
  local first = cell.contents[1]
  if first and (first.t == "Plain" or first.t == "Para") then first.content = change(first.content) end
end

-- Pandoc reads widths off the dashes under the head; ":---:" beside "---" is still no wish.
local function asks_for_widths(el)
  local least, most = 1, 0
  for _, spec in ipairs(el.colspecs) do
    least, most = math.min(least, spec[2] or 1), math.max(most, spec[2] or 1)
  end
  return most / least > 5 / 3
end

-- Columns share the slide's width by their longest cell, as in presentation/pptx/tables.py.
local function share_width(el, rows)
  if asks_for_widths(el) then return end
  local longest, total = pandoc.List(), 0
  for column = 1, #el.colspecs do
    local length = 8
    for _, row in ipairs(rows) do
      local cell = row.cells[column]
      if cell then length = math.max(length, utf8.len(pandoc.utils.stringify(cell.contents)) or 0) end
    end
    longest[column] = math.min(40, length)
    total = total + longest[column]
  end
  el.colspecs = longest:map(function(length, column)
    return { el.colspecs[column][1], length / total }
  end)
end

local function style_table(el)
  local body = pandoc.List()
  for _, part in ipairs(el.bodies) do body:extend(part.body) end
  share_width(el, pandoc.List(el.head.rows) .. body)
  for _, row in ipairs(el.head.rows) do
    for _, cell in ipairs(row.cells) do
      on_first_inlines(cell, function(inlines)
        inlines:insert(1, pandoc.RawInline("latex", "\\slidetablehead{"))
        inlines:insert(pandoc.RawInline("latex", "}"))
        return inlines
      end)
    end
  end
  for number, row in ipairs(body) do
    if row.cells[1] then
      on_first_inlines(row.cells[1], function(inlines)
        local cell = pandoc.Inlines({ pandoc.Strong(inlines) })
        if number > 1 then cell:insert(1, pandoc.RawInline("latex", "\\slidehairline ")) end
        return cell
      end)
    end
  end
  return el
end

return { { Pandoc = style_slides }, { Div = source, Table = style_table } }
