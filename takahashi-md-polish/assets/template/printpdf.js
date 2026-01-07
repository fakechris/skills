const puppeteer = require('puppeteer');
const process = require('process');

(async () => {
  const PDFMerger = (await import('pdf-merger-js')).default;
  const pagenum = parseInt(process.argv[2], 10);
  const merger = new PDFMerger();

  const browser = await puppeteer.launch();

  for (let i = 0; i <= pagenum; i++) {
    const url = `http://127.0.0.1:1949/slide.html#${i}`;
    const page = await browser.newPage();
    await page.setCacheEnabled(false);

    console.log(`render ${i + 1}/${pagenum + 1}: ${url}`);

    await page.goto(url, { waitUntil: 'networkidle2' });

    const pdfPath = `output_${i}.pdf`;
    await page.pdf({
      path: pdfPath,
      format: 'A4',
      landscape: true,
      printBackground: true,
      margin: {
        top: '0px',
        right: '0px',
        bottom: '0px',
        left: '0px'
      }
    });

    merger.add(pdfPath);
  }

  await browser.close();
  await merger.save('combined.pdf');
})();
