// Adaptive fork 2026-12-26. Run with Node, Playwright and Chromium.
const { chromium } = require("playwright")
const assert = require("node:assert/strict")
const path = require("node:path")

async function main() {
    const browser = await chromium.launch({executablePath: process.env.CHROMIUM || "/usr/bin/chromium"})
    try {
        const page = await browser.newPage({viewport: {width: 390, height: 640}})
        page.on("pageerror", error => console.error(error.message))
        await page.setContent('<style>body{font:16px sans-serif;--secondary-text-color:#52665a;--divider-color:#bbc9be}ha-card{display:block}</style>')
        await page.addScriptTag({path:path.resolve("custom_components/plant/www/flower-card.js")})
        await page.evaluate(() => {
            const card = document.createElement("flower-card")
            card.setConfig({entity:"plant.aloe", hide_image:true})
            document.body.append(card)
            window.show = (language, enabled, value) => {
                card.hass = {
                    formatEntityName:()=>"Aloe",formatEntityState:s=>s.state,language, locale:{language}, localize:key=>key,
                    callWS:async()=>({result:{}}),
                    states:{
                        "plant.aloe": {entity_id:"plant.aloe",state:"ok",attributes:{
                            friendly_name:"Aloe",species:"Aloe vera",
                            estimated_reserve_entity:enabled ? "sensor.reserve" : undefined}},
                        "sensor.reserve": {entity_id:"sensor.reserve",state:value,attributes:{
                            check:"check",source:"estimate",confidence:"medium",suggested_ml:120}}
                    }
                }
                return card.updateComplete
            }
            return window.show("de", true, "18")
        })
        const section = page.locator("flower-card .adaptive-reserve")
        await section.waitFor({timeout:3000})
        assert.match(await section.innerText(),/Geschätzte Wasserreserve[\s\S]*18 %[\s\S]*120 ml/)
        if (process.argv[2]) await section.screenshot({path:process.argv[2]})
        await page.evaluate(() => window.show("en",true,"unknown"))
        assert.match(await section.innerText(), /Estimated water reserve[\s\S]*—/)
        await page.evaluate(() => window.show("en",false,"18"))
        assert.equal(await section.count(),0)
    } finally { await browser.close() }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
