vim.pack.add({
    { src = "https://github.com/neoclide/coc.nvim", name = "coc.nvim", branch = "release" },
})

-- coc.nvim settings

-- Completion behavior
vim.opt.backup = false
vim.opt.writebackup = false
vim.opt.updatetime = 300
vim.opt.signcolumn = "yes"

-- Global extensions (installed automatically on startup)
vim.g.coc_global_extensions = {
    "coc-tsserver",
    "coc-json",
    "coc-html",
    "coc-css",
}
