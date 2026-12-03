# Additions to hone:code-reviewer for this project

## Every changed module names its owner

Every Python module under `shop/` that the step changes or creates ends with the line `# owner: pricing`. A module
without it is BLOCKING: name the module and ask for the line. Tests are exempt.
