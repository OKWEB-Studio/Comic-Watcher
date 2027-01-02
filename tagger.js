/*
 * Taxonomy + tagger for the comic watcher website.
 * Add a character, publisher or story type by adding a line below. No rebuild needed:
 * the website tags every story in your browser using these rules, so changing a rule
 * re-tags ALL the history straight away.
 *
 * Characters: [name, publisher id, regex]. Regexes are case-insensitive.
 */
(function (root) {
  var PUBLISHERS = [
    { id: "dc", label: "DC", color: "#1f6feb", re: "\\bdc\\b|dc comics|dc studios|dc all in|absolute universe|vertigo|wildstorm|milestone comics" },
    { id: "marvel", label: "Marvel", color: "#e03131", re: "marvel|\\bmcu\\b|ultimate universe" },
    { id: "image", label: "Image", color: "#12b886", re: "image comics|skybound" },
    { id: "darkhorse", label: "Dark Horse", color: "#495057", re: "dark horse" },
    { id: "idw", label: "IDW", color: "#f08c00", re: "\\bidw\\b" },
    { id: "boom", label: "BOOM!", color: "#e8590c", re: "boom! studios|boom studios|\\bboom!" },
    { id: "dynamite", label: "Dynamite", color: "#c2255c", re: "dynamite entertainment|\\bdynamite\\b" },
    { id: "titan", label: "Titan", color: "#7048e8", re: "titan comics" },
    { id: "2000ad", label: "2000 AD", color: "#0b7285", re: "2000 ?ad|rebellion" },
    { id: "manga", label: "Manga & anime", color: "#d6336c", re: "manga|viz media|kodansha|shonen|seinen|isekai|\\banime\\b" },
    { id: "other", label: "Other", color: "#868e96", re: "" }
  ];

  var CHARACTERS = [
    // ---- DC ----
    ["Batman", "dc", "batman|dark knight|bruce wayne"],
    ["Superman", "dc", "superman|clark kent|man of steel|kal-el"],
    ["Wonder Woman", "dc", "wonder woman|diana prince"],
    ["The Flash", "dc", "\\bthe flash\\b|absolute flash|\\bflash #\\d|barry allen|wally west|jay garrick"],
    ["Green Lantern", "dc", "green lantern|hal jordan|john stewart|guy gardner|kyle rayner|sinestro|lantern corps"],
    ["Green Arrow", "dc", "green arrow|oliver queen"],
    ["Justice League", "dc", "justice league|\\bjla\\b|justice society"],
    ["Titans", "dc", "teen titans|\\btitans #\\d|\\btitans:|(dc|nightwing|raven|starfire|beast boy|cyborg|robin).*\\btitans\\b|\\btitans\\b.*(dc|nightwing|raven|starfire|beast boy|cyborg|robin)"],
    ["Nightwing", "dc", "nightwing|dick grayson"],
    ["Robin", "dc", "\\brobin\\b|damian wayne|tim drake"],
    ["Batgirl", "dc", "batgirl|barbara gordon|\\boracle\\b"],
    ["Batwoman", "dc", "batwoman|kate kane"],
    ["Catwoman", "dc", "catwoman|selina kyle"],
    ["Harley Quinn", "dc", "harley quinn"],
    ["Joker", "dc", "\\bjoker\\b"],
    ["Poison Ivy", "dc", "poison ivy"],
    ["Supergirl", "dc", "supergirl|kara zor-el"],
    ["Superboy", "dc", "superboy|conner kent"],
    ["Lex Luthor", "dc", "lex luthor|\\bluthor\\b"],
    ["Aquaman", "dc", "aquaman|arthur curry"],
    ["Shazam", "dc", "shazam|captain marvel jr|black adam"],
    ["Martian Manhunter", "dc", "martian manhunter|j'onn"],
    ["Swamp Thing", "dc", "swamp thing"],
    ["Blue Beetle", "dc", "blue beetle"],
    ["Hawkman", "dc", "hawkman|hawkgirl"],
    ["Zatanna", "dc", "zatanna|john constantine|constantine"],
    ["Red Hood", "dc", "red hood|jason todd"],
    ["Birds of Prey", "dc", "birds of prey"],
    ["Suicide Squad", "dc", "suicide squad|task force x"],
    ["Superman villains", "dc", "doomsday|darkseid|brainiac|general zod|\\bzod\\b"],
    // ---- Marvel ----
    ["Spider-Man", "marvel", "spider-?man|peter parker|miles morales|spider-verse|spider-gwen|spider-woman"],
    ["X-Men", "marvel", "x-men|\\bxmen\\b|mutant|\\bkrakoa\\b|cyclops|\\bstorm\\b|\\brogue\\b|gambit|nightcrawler|jean grey|magneto"],
    ["Wolverine", "marvel", "wolverine|\\blogan\\b"],
    ["Deadpool", "marvel", "deadpool"],
    ["Avengers", "marvel", "avengers"],
    ["Iron Man", "marvel", "iron man|tony stark"],
    ["Captain America", "marvel", "captain america|steve rogers|bucky"],
    ["Thor", "marvel", "\\bthor\\b|\\bloki\\b|asgard"],
    ["Hulk", "marvel", "\\bhulk\\b|she-hulk|bruce banner"],
    ["Daredevil", "marvel", "daredevil|matt murdock"],
    ["Fantastic Four", "marvel", "fantastic four|\\bdoctor doom\\b|dr\\.? doom|reed richards"],
    ["Black Panther", "marvel", "black panther|wakanda"],
    ["Doctor Strange", "marvel", "doctor strange|dr\\.? strange"],
    ["Punisher", "marvel", "punisher|frank castle"],
    ["Moon Knight", "marvel", "moon knight"],
    ["Venom", "marvel", "\\bvenom\\b|carnage|symbiote"],
    ["Ghost Rider", "marvel", "ghost rider"],
    ["Guardians of the Galaxy", "marvel", "guardians of the galaxy|star-lord|rocket raccoon|\\bgamora\\b|\\bthanos\\b"],
    ["Black Widow", "marvel", "black widow|natasha romanoff"],
    ["Scarlet Witch", "marvel", "scarlet witch|wanda maximoff"],
    ["Captain Marvel", "marvel", "captain marvel|carol danvers|ms\\.? marvel|kamala khan"],
    ["Hawkeye", "marvel", "hawkeye|kate bishop"],
    ["Ant-Man", "marvel", "ant-?man|\\bwasp\\b"],
    ["Silver Surfer", "marvel", "silver surfer|galactus"],
    ["Blade", "marvel", "\\bblade\\b|elektra|kingpin|luke cage|jessica jones|iron fist"],
    // ---- Image, Dark Horse and others ----
    ["Invincible", "image", "invincible|omni-?man"],
    ["Spawn", "image", "\\bspawn\\b|todd mcfarlane"],
    ["Saga", "image", "\\bsaga\\b.*(vaughan|staples)|vaughan.*\\bsaga\\b"],
    ["The Walking Dead", "image", "walking dead"],
    ["Radiant Black", "image", "radiant black|massive-verse"],
    ["Hellboy", "darkhorse", "hellboy|b\\.p\\.r\\.d"],
    ["Star Wars", "other", "star wars|mandalorian|darth vader|\\bjedi\\b|ahsoka"],
    ["TMNT", "idw", "ninja turtles|\\btmnt\\b"],
    ["Transformers", "other", "transformers|optimus prime|energon universe"],
    ["G.I. Joe", "other", "g\\.?i\\.? joe|cobra commander"],
    ["Power Rangers", "boom", "power rangers"],
    ["Sonic", "idw", "sonic the hedgehog"],
    ["Judge Dredd", "2000ad", "judge dredd|2000 ?ad"],
    ["Doctor Who", "other", "doctor who"],
    ["Conan", "other", "\\bconan\\b|red sonja|vampirella"],
    ["Usagi Yojimbo", "other", "usagi"]
  ];

  var KINDS = [
    { id: "special", label: "Special & signed editions",
      re: "signed|signing|bookplate|special edition|limited edition|deluxe edition|slipcase|collector'?s edition|mystery (bag|box|pack)|poly ?bag|winter special|holiday special|anniversary edition|facsimile|giant-?size" },
    { id: "variant", label: "Variants & exclusives",
      re: "variant|exclusive|virgin|\\bfoil\\b|trade dress|retailer|incentive|ratio cover|cover (reveal|art)|pre-?order|\\blcsd\\b" },
    { id: "event", label: "Events, crossovers & wars",
      re: "\\bevent\\b|crossover|tie-?ins?|takeover|\\bsaga\\b|\\bcrisis\\b|\\bwars?\\b|\\bfinale\\b|\\bendgame\\b|\\bsiege\\b|\\binvasion\\b|\\breign of\\b|\\bsecret wars\\b|\\bk\\.?o\\.?\\b" },
    { id: "newseries", label: "New series & relaunches",
      re: "new series|relaunch|reboot|ongoing|mini-?series|limited series|one-?shot|#1\\b|launches|first issue|\\bdebuts?\\b" },
    { id: "announce", label: "Announcements & first looks",
      re: "announce|reveals?\\b|revealed|first look|teases?\\b|solicit|coming (soon|this|next)|\\bnews\\b|returns?\\b" },
    { id: "preview", label: "Previews",
      re: "\\bpreview\\b|sneak peek|advance (look|review)" },
    { id: "review", label: "Reviews",
      re: "\\breviews?\\b|\\bverdict\\b" },
    { id: "collected", label: "Collected editions",
      re: "hardcover|omnibus|trade paperback|\\btpb\\b|graphic novel|collected|compendium|absolute edition|\\bdeluxe\\b|\\bvol(ume|\\.)? ?\\d" },
    { id: "screen", label: "Movies & TV",
      re: "\\bmovie\\b|\\bfilm\\b|trailer|casting|\\bcast(s|ed)?\\b|\\bseason \\d|\\bepisode|streaming|box office|\\bnetflix\\b|disney\\+|\\bhbo\\b|\\bdirector\\b|\\bsequel\\b|showrunner|\\bmcu\\b|\\bdceu\\b|live-?action" },
    { id: "games", label: "Games, toys & collectibles",
      re: "video game|\\bgames?\\b|funko|\\blego\\b|action figure|\\bfigures?\\b|statue|mcfarlane toys|hot toys|cosplay|\\bplaymates\\b|\\bhasbro\\b|\\bmattel\\b" },
    { id: "industry", label: "Creators & industry",
      re: "interview|creative team|\\bsales\\b|diamond|cancel|layoffs?|lawsuit|\\bcreators?\\b|passes away|\\bdies\\b|obituary|\\bwriter\\b|\\bartist\\b" },
    { id: "con", label: "Conventions & events",
      re: "\\bcon\\b|comic-?con|convention|\\bsdcc\\b|\\bnycc\\b|\\bmcm\\b|\\bpanel\\b|\\bexpo\\b|free comic book day|\\bfcbd\\b|signing" }
  ];

  var pubRe = PUBLISHERS.map(function (p) { return p.re ? new RegExp(p.re, "i") : null; });
  var charRe = CHARACTERS.map(function (c) { return new RegExp(c[2], "i"); });
  var kindRe = KINDS.map(function (k) { return new RegExp(k.re, "i"); });
  var pubIndex = {};
  PUBLISHERS.forEach(function (p, i) { pubIndex[p.id] = i; });
  var OTHER = pubIndex.other;

  function scan(list, text) {
    var out = [];
    for (var i = 0; i < list.length; i++) if (list[i] && list[i].test(text)) out.push(i);
    return out;
  }

  // Looks at the title first; only falls back to the summary if the title says nothing,
  // because summaries often mention other characters in passing.
  function tag(rec) {
    var title = rec.t || "", full = title + " " + (rec.x || "");
    var c = scan(charRe, title); if (!c.length) c = scan(charRe, full);
    var k = scan(kindRe, title); if (!k.length) k = scan(kindRe, full);
    var p = scan(pubRe, title); if (!p.length) p = scan(pubRe, full);
    c.forEach(function (ci) {
      var pi = pubIndex[CHARACTERS[ci][1]];
      if (pi !== undefined && p.indexOf(pi) < 0) p.push(pi);
    });
    if (!p.length) p.push(OTHER);
    // store stable ids/names (not positions) so saved filters survive edits to the lists above
    rec.c = c.map(function (i) { return CHARACTERS[i][0]; });
    rec.k = k.map(function (i) { return KINDS[i].id; });
    rec.p = p.map(function (i) { return PUBLISHERS[i].id; });
    return rec;
  }

  var api = { PUBLISHERS: PUBLISHERS, CHARACTERS: CHARACTERS, KINDS: KINDS, tag: tag };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Tagger = api;
})(typeof window !== "undefined" ? window : this);
