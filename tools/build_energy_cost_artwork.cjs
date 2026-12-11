/* Optional authoring tool only: node tools/build_energy_cost_artwork.cjs (requires sharp). */
const path = require("node:path");
const sharp = require("sharp");
const base = path.join(__dirname, "..", "grid_monitor", "static", "images", "articles",
    "hidden-cost-of-unreliable-electricity-nigeria");

async function build() {
    for (const width of [640, 1280]) {
        await sharp(base + ".svg").resize(width, width * 9 / 16)
            .webp({quality: 86, effort: 6})
            .toFile(base + (width === 640 ? "-640" : "") + ".webp");
    }
    // Preserve the entire 16:9 illustration inside a 1200x630 social canvas.
    await sharp(base + ".svg").resize(1200, 630, {fit: "contain", background: "#f8fafc"})
        .png({compressionLevel: 9, palette: true, colours: 128})
        .toFile(base + "-social.png");
}
build().catch((error) => { console.error(error.message); process.exitCode = 1; });
