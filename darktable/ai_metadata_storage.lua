local dt = require "darktable"
local dkjson = require "lib/dkjson"  -- shipped with darktable-org/lua-scripts under lib/

-- Pfade anpassen
local PYTHON = "/Users/jannis/path/to/venv/bin/python3"
local SCRIPT = "/Users/jannis/path/to/ai-images-metadata/aim.py"

local function sync_to_darktable(image, data)
  if data.headline and data.headline ~= "" and data.headline ~= "N/A" then
    image.title = data.headline
  end
  if data.description and data.description ~= "" and data.description ~= "N/A" then
    image.description = data.description
  end
  if data.keywords then
    for _, kw in ipairs(data.keywords) do
      if kw and kw ~= "" then
        local tag = dt.tags.create(kw)
        dt.tags.attach(tag, image)
      end
    end
  end
end

local function ai_metadata_store(storage, image, format, filename, number, total, high_quality, extra_data)
  dt.print(string.format("AI Metadata: %s (%d/%d)", image.filename, number, total))

  local cmd = string.format('%s "%s" --json "%s"', PYTHON, SCRIPT, filename)
  local handle = io.popen(cmd)
  if not handle then
    dt.print_error("Konnte aim.py nicht starten")
    return
  end

  -- stdout kann Fremdzeilen enthalten: erste Zeile nehmen, die wie JSON aussieht
  local output = nil
  for line in handle:lines() do
    if line:sub(1, 1) == "{" then
      output = line
      break
    end
  end
  handle:close()

  if not output then
    dt.print_error("Keine Ausgabe von aim.py für " .. filename)
    return
  end

  local data, _, err = dkjson.decode(output)
  if not data then
    dt.print_error("JSON-Parsing fehlgeschlagen: " .. tostring(err) .. " | " .. output)
    return
  end

  sync_to_darktable(image, data)
end

local function ai_metadata_supported(storage, format)
  -- aim.py/exiftool kann nur mit JPEGs umgehen
  return format.extension == "jpg" or format.extension == "jpeg"
end

dt.register_storage(
  "ai_metadata_export",
  "AI Metadata (Ollama/exiftool)",
  ai_metadata_store,
  nil,                    -- finalize
  ai_metadata_supported,
  nil                     -- initialize
)
