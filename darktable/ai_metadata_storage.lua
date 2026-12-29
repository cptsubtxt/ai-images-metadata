--[[
  Export-Ziel "AI Metadata": ruft je exportiertem JPEG aim.py auf und übernimmt
  Titel, Beschreibung und Tags zusätzlich in die darktable-Datenbank.

  Braucht keine weiteren Lua-Bibliotheken. install.py trägt die beiden Pfade ein
  und legt die Datei im darktable-Konfigurationsordner ab.
]]
local dt = require "darktable"

local PYTHON = [[@PYTHON@]]
local SCRIPT = [[@SCRIPT@]]

local MODULE = "ai_metadata"
local WINDOWS = dt.configuration.running_os == "windows"

-- Liest die JSON-Zeile von aim.py: ein Objekt mit Texten und Textlisten.
local ESCAPES = { b = "\b", f = "\f", n = "\n", r = "\r", t = "\t" }

local function parse_json(text)
  local pos = 1

  local function skip() pos = text:find("[^%s]", pos) or #text + 1 end

  local function expect(char)
    skip()
    if text:sub(pos, pos) ~= char then error("erwartet: " .. char .. " an Stelle " .. pos, 0) end
    pos = pos + 1
  end

  local function parse_string()
    expect('"')
    local parts = {}
    while true do
      local stop = text:find('["\\]', pos)
      if not stop then error("Text nicht beendet", 0) end
      parts[#parts + 1] = text:sub(pos, stop - 1)
      pos = stop + 1
      if text:sub(stop, stop) == '"' then return table.concat(parts) end
      local char = text:sub(pos, pos)
      pos = pos + 1
      if char == "u" then
        local code = tonumber(text:sub(pos, pos + 3), 16)
        if not code then error("ungültiges Zeichen an Stelle " .. pos, 0) end
        pos = pos + 4
        local low = text:match("^\\u([dD][c-fC-F]%x%x)", pos)
        if code >= 0xD800 and code < 0xDC00 and low then  -- z. B. Emoji: zwei Hälften
          code = 0x10000 + (code - 0xD800) * 0x400 + (tonumber(low, 16) - 0xDC00)
          pos = pos + 6
        end
        parts[#parts + 1] = utf8.char(code)
      else
        parts[#parts + 1] = ESCAPES[char] or char
      end
    end
  end

  local function next_or_close(close)
    skip()
    if text:sub(pos, pos) == close then
      pos = pos + 1
      return false
    end
    expect(",")
    return true
  end

  local function parse_list()
    expect("[")
    local list = {}
    skip()
    if text:sub(pos, pos) == "]" then
      pos = pos + 1
      return list
    end
    repeat list[#list + 1] = parse_string() until not next_or_close("]")
    return list
  end

  expect("{")
  local result = {}
  repeat
    local key = parse_string()
    expect(":")
    skip()
    result[key] = text:sub(pos, pos) == "[" and parse_list() or parse_string()
  until not next_or_close("}")
  return result
end

local function target_dir()
  return dt.preferences.read(MODULE, "target_dir", "string") or ""
end

-- Startet aim.py, das die Datei danach in den Zielordner verschiebt. Gibt die JSON-Zeilen zurück.
local function run_aim(filename, folder)
  local command, batch
  if WINDOWS then
    -- Umweg über eine Batchdatei: nur so kommen Umlaute und Leerzeichen in Pfaden sicher an
    batch = dt.configuration.tmp_dir .. "\\aim_run.bat"
    local file = io.open(batch, "w")
    if not file then return {} end
    local line = string.format('"%s" "%s" --json --move-to "%s" "%s"', PYTHON, SCRIPT,
      (folder:gsub("\\$", "\\.")), filename)  -- "D:\" würde das Anführungszeichen maskieren
    file:write("@echo off\nchcp 65001>nul\n" .. line:gsub("%%", "%%%%") .. "\n")
    file:close()
    command = '"' .. batch .. '"'
  else
    local function quote(s) return "'" .. s:gsub("'", "'\\''") .. "'" end
    command = quote(PYTHON) .. " " .. quote(SCRIPT) .. " --json --move-to " .. quote(folder) .. " " .. quote(filename)
  end

  local handle = io.popen(command)
  if not handle then return {} end
  local output = {}
  -- stdout kann Fremdzeilen enthalten: nur Zeilen nehmen, die wie JSON aussehen
  for line in handle:lines() do
    if line:sub(1, 1) == "{" then output[#output + 1] = line end
  end
  handle:close()
  if batch then os.remove(batch) end
  return output
end

local function sync_to_darktable(image, data)
  if data.headline and data.headline ~= "" and data.headline ~= "N/A" then
    image.title = data.headline
  end
  if data.description and data.description ~= "" and data.description ~= "N/A" then
    image.description = data.description
  end
  for _, kw in ipairs(data.keywords or {}) do
    if kw ~= "" then
      dt.tags.attach(dt.tags.create(kw), image)
    end
  end
end

local function ai_metadata_store(storage, image, format, filename, number, total, high_quality, extra_data)
  dt.print(string.format("AI Metadata: %s (%d/%d)", image.filename, number, total))

  local problems = {}
  local data = {}
  for _, line in ipairs(run_aim(filename, target_dir())) do
    local ok, result = pcall(parse_json, line)
    if ok then
      for key, value in pairs(result) do data[key] = value end
    else
      problems[#problems + 1] = "Antwort nicht lesbar"
      dt.print_error("JSON-Parsing fehlgeschlagen: " .. tostring(result) .. " | " .. line)
    end
  end

  if data.headline then
    sync_to_darktable(image, data)
  elseif #problems == 0 then
    problems[1] = "keine Metadaten, läuft Ollama?"
  end
  if not data.moved_to then
    problems[#problems + 1] = "nicht im Zielordner, Datei liegt unter " .. filename
  end

  if #problems > 0 then
    local message = "AI Metadata: " .. image.filename .. ": " .. table.concat(problems, "; ")
    dt.print(message)
    dt.print_error(message)
  else
    dt.print("AI Metadata: gespeichert unter " .. data.moved_to)
  end
end

-- Ohne Zielordner nichts exportieren: Die Dateien blieben sonst im temporären Ordner liegen.
local function ai_metadata_initialize(storage, format, images, high_quality, extra_data)
  if target_dir() == "" then
    dt.print("AI Metadata: bitte zuerst im Exportmodul einen Zielordner wählen")
    return {}
  end
  return images
end

local function ai_metadata_supported(storage, format)
  -- aim.py/exiftool kann nur mit JPEGs umgehen
  return format.extension == "jpg" or format.extension == "jpeg"
end

-- darktable-cli hat keine Oberfläche und damit keine Widgets
local widget = nil
if dt.new_widget then
  widget = dt.new_widget("box"){
    orientation = "vertical",
    dt.new_widget("label"){ label = "Zielordner", halign = "start" },
    dt.new_widget("file_chooser_button"){
      title = "Zielordner wählen",
      tooltip = "Hier landen die fertigen JPGs. Vorhandene Dateien werden nicht überschrieben.",
      value = target_dir(),
      is_directory = true,
      changed_callback = function(self) dt.preferences.write(MODULE, "target_dir", "string", self.value or "") end
    }
  }
end

dt.register_storage(
  "ai_metadata_export",
  "AI Metadata (Ollama/exiftool)",
  ai_metadata_store,
  nil,                    -- finalize
  ai_metadata_supported,
  ai_metadata_initialize,
  widget
)
