//! sculta-roblox: headless Roblox Studio asset pipeline (CLI + opt-in MCP).

use sculta_roblox::request::Params;
use sculta_roblox::{build, emit, limits_text, mcp, summary_text, RobloxError};
use std::io::Read;
use std::path::PathBuf;
use std::process;

fn help() {
    println!(
        "sculta-roblox {} — Sculta → Roblox Studio (studs, Y-up, MeshPart budgets)\n\
         \n\
         USAGE:\n\
           sculta-roblox build <input|-> --out-dir DIR [options]   write meshes + manifest + Luau + preview\n\
           sculta-roblox check <input|->  [options]                audit only (no files unless --out-dir)\n\
           sculta-roblox limits                                    print conventions and budgets\n\
           sculta-roblox --mcp [--root DIR]...                     opt-in stdio MCP server\n\
         \n\
         <input> is a Sculta-Pipe script (.sculta/.txt), a mesh (.glb/.obj/.stl), or '-' for stdin.\n\
         Use --code '<script>' to pass the script inline.\n\
         \n\
         OPTIONS:\n\
           --out-dir DIR        output folder        --name NAME        model name (default: input stem)\n\
           --format LIST        obj,glb,luau,all (default obj,luau)\n\
           --unit U             stud (default for scripts) | scene | m | cm | mm | in | ft\n\
           --scale F            extra multiplier     --pivot P          center (default) | bottom | origin\n\
           --max-tris N         per-MeshPart budget  --max-extent F     studs per side\n\
           --fit                decimate parts over budget\n\
           --no-ground          keep original height (default: lowest point on y=0)\n\
           --y-up               input is already Y-up\n\
           --preview PATH       write preview PNG    --no-preview       skip the default preview.png\n\
           --view V             quad|iso|front|back|left|right|top      --size PX\n\
           --no-ref             omit the reference avatar\n\
           --eye X,Y,Z --look X,Y,Z [--fov DEG]   free perspective camera (Roblox studs, Y-up) for close-ups\n\
           --json               print the manifest as JSON\n\
         \n\
         Exit codes: 0 ok, 1 runtime error, 2 usage error, 3 audit found errors.",
        env!("CARGO_PKG_VERSION")
    );
}

fn fail(e: RobloxError) -> ! {
    eprintln!("error: {e}");
    process::exit(match e {
        RobloxError::Usage(_) => 2,
        _ => 1,
    });
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.is_empty() || args.iter().any(|a| a == "--help" || a == "-h") {
        help();
        return;
    }
    if args.iter().any(|a| a == "--version" || a == "-V") {
        println!("sculta-roblox {}", env!("CARGO_PKG_VERSION"));
        return;
    }
    if args[0] == "--mcp" {
        let mut roots: Vec<PathBuf> = std::env::var("SCULTA_MCP_ROOT")
            .map(|v| std::env::split_paths(&v).collect())
            .unwrap_or_default();
        let mut i = 1;
        while i < args.len() {
            if args[i] == "--root" && i + 1 < args.len() {
                roots.push(PathBuf::from(&args[i + 1]));
                i += 1;
            }
            i += 1;
        }
        if let Err(e) = mcp::run_mcp_stdio_with_roots(&roots) {
            fail(e);
        }
        return;
    }
    match args[0].as_str() {
        "limits" => println!("{}", limits_text()),
        cmd @ ("build" | "check") => run(cmd, &args[1..]),
        other => fail(RobloxError::Usage(format!(
            "unknown command '{other}' (try --help)"
        ))),
    }
}

fn run(cmd: &str, args: &[String]) {
    let mut p = Params::default();
    let mut json = false;
    let mut no_preview = false;
    let mut input: Option<String> = None;
    let mut i = 0;
    macro_rules! val {
        () => {{
            i += 1;
            match args.get(i) {
                Some(v) => v.clone(),
                None => fail(RobloxError::Usage(format!("{} needs a value", args[i - 1]))),
            }
        }};
    }
    macro_rules! num {
        ($t:ty) => {{
            let v = val!();
            v.parse::<$t>().unwrap_or_else(|_| {
                fail(RobloxError::Usage(format!(
                    "{} expects a number, got '{v}'",
                    args[i - 1]
                )))
            })
        }};
    }
    while i < args.len() {
        match args[i].as_str() {
            "--out-dir" => p.out_dir = Some(val!()),
            "--name" => p.name = Some(val!()),
            "--format" => p.formats = Some(val!()),
            "--unit" => p.unit = Some(val!()),
            "--scale" => p.scale = Some(num!(f64)),
            "--pivot" => p.pivot = Some(val!()),
            "--max-tris" => p.max_tris = Some(num!(usize)),
            "--max-extent" => p.max_extent = Some(num!(f64)),
            "--fit" => p.fit = true,
            "--no-ground" => p.no_ground = true,
            "--y-up" => p.y_up = true,
            "--preview" => p.preview_path = Some(val!()),
            "--no-preview" => no_preview = true,
            "--view" => p.view = Some(val!()),
            "--size" => p.size = Some(num!(usize)),
            "--no-ref" => p.no_ref = true,
            "--eye" => p.eye = Some(val!()),
            "--look" => p.look = Some(val!()),
            "--fov" => p.fov = Some(num!(f64)),
            "--json" => json = true,
            "--code" => p.code = Some(val!()),
            a if a.starts_with("--") => fail(RobloxError::Usage(format!("unknown option '{a}'"))),
            a => {
                if input.replace(a.to_string()).is_some() {
                    fail(RobloxError::Usage("only one input is allowed".into()));
                }
            }
        }
        i += 1;
    }
    if p.code.is_none() {
        match input.as_deref() {
            Some("-") => {
                let mut s = String::new();
                if let Err(e) = std::io::stdin().read_to_string(&mut s) {
                    fail(e.into());
                }
                p.code = Some(s);
            }
            Some(path) => p.path = Some(path.to_string()),
            None => fail(RobloxError::Usage(
                "missing input (script path, mesh path, '-' or --code)".into(),
            )),
        }
    }
    if cmd == "build" {
        if p.out_dir.is_none() {
            fail(RobloxError::Usage(
                "build needs --out-dir (use 'check' to audit only)".into(),
            ));
        }
        p.want_preview = !no_preview;
    }
    let req = p.into_request(&[]).unwrap_or_else(|e| fail(e));
    let name = req.model_name.clone();
    let report = build(req).unwrap_or_else(|e| fail(e));
    if json {
        let m = emit::manifest(&report.prepared, &report.label, &report.files);
        println!("{}", serde_json::to_string_pretty(&m).unwrap_or_default());
    } else {
        eprintln!("model: {name}");
        print!("{}", summary_text(&report));
    }
    if report.prepared.error_count() > 0 {
        process::exit(3);
    }
}
