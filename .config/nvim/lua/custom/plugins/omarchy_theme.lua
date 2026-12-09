local theme_file = vim.fn.stdpath 'config' .. '/lua/custom/plugins/theme.lua'
local chunk, load_error = loadfile(theme_file)
if not chunk then
  vim.notify(('Could not load Omarchy theme file %s: %s'):format(theme_file, load_error), vim.log.levels.WARN)
  return
end

local ok, specs = pcall(chunk)
if not ok then
  vim.notify(('Could not read Omarchy theme file %s: %s'):format(theme_file, specs), vim.log.levels.ERROR)
  return
end

if type(specs) ~= 'table' then
  vim.notify(('Invalid Omarchy theme file %s: expected a plugin-spec table'):format(theme_file), vim.log.levels.ERROR)
  return
end

local colorscheme
for _, spec in ipairs(specs) do
  if type(spec) == 'table' and type(spec.opts) == 'table' and type(spec.opts.colorscheme) == 'string' then
    colorscheme = spec.opts.colorscheme
    break
  end
end

if not colorscheme then
  vim.notify(('No colorscheme found in Omarchy theme file %s'):format(theme_file), vim.log.levels.WARN)
  return
end

local theme_plugin
for _, spec in ipairs(specs) do
  if type(spec) == 'table' then
    local repo = type(spec[1]) == 'string' and spec[1] or spec.src
    local plugin_name = spec.name
    if not plugin_name and type(repo) == 'string' then
      plugin_name = repo:match '([^/]+)$'
      if plugin_name then plugin_name = plugin_name:gsub('%.nvim$', '') end
    end

    if plugin_name == colorscheme and type(repo) == 'string' then
      theme_plugin = {
        src = repo:match '^https?://' and repo or ('https://github.com/' .. repo),
        version = spec.branch or spec.version,
        opts = spec.opts,
      }
      break
    end
  end
end

if not theme_plugin then
  vim.notify(('No plugin for colorscheme "%s" found in %s'):format(colorscheme, theme_file), vim.log.levels.WARN)
  return
end

vim.pack.add {
  {
    src = theme_plugin.src,
    version = theme_plugin.version,
  },
}

if theme_plugin.opts then
  local theme = require(colorscheme)
  if type(theme.setup) ~= 'function' then
    vim.notify(('Colorscheme plugin "%s" does not expose a setup() function'):format(colorscheme), vim.log.levels.ERROR)
    return
  end
  theme.setup(theme_plugin.opts)
end

vim.cmd.colorscheme(colorscheme)
