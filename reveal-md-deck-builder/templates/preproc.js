// Split slides by heading levels.
// #  -> horizontal slide (x)
// ## -> vertical slide (y)
module.exports = (markdown) => {
  return new Promise((resolve) => {
    const out = markdown
      .split('\n')
      .map((line) => {
        if (/^###\s/.test(line)) return line;
        if (/^##\s/.test(line)) return `\n-~-\n${line}`;
        if (/^#\s/.test(line)) return `\n-~~-\n${line}`;
        return line;
      })
      .join('\n');
    resolve(out);
  });
};
