-- How large the code, the pictures and the text of a slide may be, for slides.lua.

local here = ...
local parts = dofile(pandoc.path.join({ here, "..", "..", "common", "filters", "slide-parts.lua" }))

-- Every measure is a point of a slide 720 wide and 405 high, as the theme's \slidept.
local WIDTH, BOTTOM, GAP = 633, 361, 6
-- Longer titles start one size smaller; the same as SHORT_TITLE in presentation/pptx/fit_titles.py.
local SHORT_TITLE = 34
-- What shrinks for a full slide, in this order: from, down to, by.
local LARGEST = { code = 14, picture = 235, text = 18 }
local SHRINKING = { { "code", 8, 1 }, { "picture", 110, 5 }, { "text", 11, 1 } }

local advances = (function()
  local file = assert(io.open(pandoc.path.join({ here, "..", "pptx", "roboto-widths.json" })))
  local text = file:read("a")
  file:close()
  return pandoc.json.decode(text, false)
end)()

local function text_width(text, size, bold)
  local sum = 0
  for _, code in utf8.codes(text) do
    local pair = advances[tostring(code)]
    sum = sum + (pair and pair[bold and 2 or 1] or 600)
  end
  return sum * size / 1000
end

local function line_count(content, size, width, bold)
  local lines, used, space = 1, 0, text_width(" ", size, bold)
  for word in pandoc.utils.stringify(content):gmatch("%S+") do
    local wide = text_width(word, size, bold)
    if used > 0 and used + space + wide > width then
      lines, used = lines + 1, wide
    else
      used = used + (used > 0 and space or 0) + wide
    end
  end
  return lines
end

-- HEIGHT[type](el, width, look, size, gap) is how high an element gets on a slide with this look.
local HEIGHT = {}

local function height(blocks, width, look, size, gap)
  local sum = 0
  for _, el in ipairs(blocks) do
    local measure = HEIGHT[el.t]
    if measure then sum = sum + measure(el, width, look, size, gap) end
  end
  return sum
end

local function share(text)
  local percent = (text or ""):match("^([%d.]+)%%$")
  return percent and tonumber(percent) / 100
end

local function picture_height(image, width, look)
  local _, file = parts.find_picture(image.src)
  local known, size = false, nil
  if file then
    known, size = pcall(pandoc.image.size, file:read("a"))
    file:close()
  end
  local ratio = known and size.height / size.width or 1
  local wide, high = share(image.attributes.width), share(image.attributes.height)
  if wide or high then return math.min((high or 1) * BOTTOM, (wide or 1) * width * ratio) end
  look.has.picture = true
  local natural = known and size.height / size.dpi_vert * 114 or look.picture
  return math.min(look.picture, natural, width * ratio)
end

local function paragraph(el, width, look, size, gap)
  local text = pandoc.utils.stringify(el)
  -- Pandoc's pause takes no room.
  if text == ". . ." then return 0 end
  local pictures, formulas = 0, 0
  el:walk({
    Image = function(image) pictures = math.max(pictures, picture_height(image, width, look)) end,
    Math = function(math) if math.mathtype == "DisplayMath" then formulas = formulas + 1 end end,
  })
  if pictures > 0 then return pictures + gap end
  return line_count(text, size, width) * size * 1.28 + formulas * 3.2 * size + gap
end
HEIGHT.Para, HEIGHT.Plain = paragraph, paragraph

function HEIGHT.LineBlock(el, _, _, size, gap) return #el.content * size * 1.28 + gap end

function HEIGHT.Header(el, width, _, size, gap)
  return line_count(el.content, size, width, true) * size * 1.28 + 2 * gap
end

function HEIGHT.BlockQuote(el, width, look, size, gap)
  return height(el.content, width - 36, look, 0.87 * size, gap)
end

local function list(indent)
  return function(el, width, look, size, gap)
    local sum = 0
    for _, item in ipairs(el.content) do
      for _, block in ipairs(item) do
        local nested = block.t == "BulletList" or block.t == "OrderedList"
        sum = sum + height({ block }, width - indent, look, nested and 0.89 * size or size, gap)
      end
    end
    return sum
  end
end
HEIGHT.BulletList, HEIGHT.OrderedList = list(18), list(27)

function HEIGHT.DefinitionList(el, width, look, size, gap)
  local sum = 0
  for _, item in ipairs(el.content) do
    for _, blocks in ipairs(item[2]) do
      sum = sum + height(blocks, width - 18, look, size, gap)
    end
  end
  return sum
end

function HEIGHT.CodeBlock(el, width, look)
  look.has.code = true
  local numbered = el.attributes.linenos or el.classes:includes("numberLines")
  local letters = (width - 20 - (numbered and 18 or 0)) / (look.code * 0.525)
  local lines = 0
  for line in (el.text .. "\n"):gmatch("([^\n]*)\n") do
    lines = lines + math.max(1, math.ceil((utf8.len(line) or #line) / letters))
  end
  return 42 + (el.attributes.title and 16 or 0) + lines * look.code * 1.2
end

function HEIGHT.Table(el, width)
  local sum = #el.caption.long > 0 and 32 or 6
  local rows = pandoc.List()
  rows:extend(el.head.rows)
  for _, body in ipairs(el.bodies) do rows:extend(body.body) end
  for _, row in ipairs(rows) do
    local lines = 1
    for column, cell in ipairs(row.cells) do
      local wide = (el.colspecs[column][2] or 1 / #el.colspecs) * width - 12
      lines = math.max(lines, line_count(cell.contents, 14, wide, column == 1))
    end
    sum = sum + 10.5 + lines * 17.5
  end
  return sum
end

function HEIGHT.Figure(el, width, look, _, gap)
  local sum = gap
  el:walk({ Image = function(image) sum = sum + picture_height(image, width, look) end })
  if #el.caption.long > 0 then sum = sum + 22 + line_count(el.caption.long, 14, width) * 17.5 end
  return sum
end

local function panel(title, content, width, look, size)
  local head = title ~= "" and line_count(title, 16, width - 24, true) * 20 + 4 or 0
  return 21 + head + height(content, width - 24, look, math.min(14, size), 4)
end

function HEIGHT.Div(el, width, look, size, gap)
  local class = el.classes[1]
  if class == "notes" or class == "source" then return 0 end
  if class == "columns" then
    local columns = parts.columns(el)
    local shares = parts.column_shares(columns)
    local tallest = 0
    for number, column in ipairs(columns) do
      local wide = shares[number] * width
      tallest = math.max(tallest, height(column.content, wide, look, size, gap))
    end
    return tallest + 8
  end
  if class == "tab-set" then
    local sum = 0
    for _, tab in ipairs(parts.tabs(el)) do
      local code = #tab.content == 1 and tab.content[1].t == "CodeBlock"
      sum = sum + (code and 16 + height(tab.content, width, look)
        or panel(tab.attributes.title or "Tab", tab.content, width, look, size))
    end
    return sum
  end
  if parts.BLOCKS[class] or parts.THEOREMS[class] then
    local title = parts.THEOREMS[class] and class or parts.panel_title(el)
    return panel(title, el.content, width, look, size)
  end
  return height(el.content, width, look, size, gap)
end

local function footnotes(blocks)
  local sum = 0
  pandoc.Blocks(blocks):walk({
    Note = function(note) sum = sum + line_count(note.content, 11, WIDTH) * 13.5 end,
  })
  return sum
end

-- Where the slide's body starts, which \slide@trytitle in beamerouterthemebrand.sty decides.
local function body_top(title)
  if title == "" then return 0.08 end
  if utf8.len(title) <= SHORT_TITLE and text_width(title, 36, true) <= WIDTH then return 0.20 end
  return text_width(title, 26, true) <= WIDTH and 0.18 or 0.26
end

-- The largest code, pictures and text with which the slide holds BODY, as \slidelook{...}.
local function look_for(header, body)
  local title = header and pandoc.utils.stringify(header) or ""
  local look = { has = { text = true }, code = LARGEST.code, picture = LARGEST.picture, text = LARGEST.text }
  local room = BOTTOM - 405 * body_top(title) - footnotes(body)
  local function fits() return height(body, WIDTH, look, look.text, GAP) - GAP <= room end
  local flows = header and (header.classes:includes("allowframebreaks")
    or header.attributes.layout == "closing")
  local full = not flows and not fits()
  for _, step in ipairs(SHRINKING) do
    local key, least, by = step[1], step[2], step[3]
    while full and look.has[key] and look[key] > least do
      look[key] = look[key] - by
      full = not fits()
    end
  end
  local keys = pandoc.List()
  if (utf8.len(title) or 0) > SHORT_TITLE then keys:insert("title=30") end
  if look.has.code then keys:insert("code=" .. look.code) end
  if look.picture < LARGEST.picture then
    keys:insert(string.format("picture=%.3f", look.picture / 405))
  end
  if look.text < LARGEST.text then keys:insert("text=" .. look.text) end
  if #keys == 0 then return nil end
  return pandoc.RawBlock("latex", "\\slidelook{" .. table.concat(keys, ", ") .. "}")
end

return look_for
