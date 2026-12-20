//! `sculta-roblox`: evaluate a Sculta-Pipe script and export it for Roblox.

use sculta_core::Scene;
use sculta_lang::{eval_script, Dialect};
use sculta_roblox::{export_scene, to_luau, to_obj, to_rbxmx, Options};
use std::io::Read;
use std::process::ExitCode;

const HELP: &str = "sculta-roblox: export a Sculta-Pipe script for Roblox (Y-up, studs)

USAGE: sculta-roblox <script.sculta | -> [--luau Model.luau] [--obj model.obj] [--rbxmx Parts.rbxmx]
                     [--studs-per-metre N] [--smooth DEG] [--max-tris N] [--ground] [--no-primitives] [--balls]

  --luau   Luau data module for a loader (see roblox/loader.lx)
  --obj    Wavefront OBJ with normals, for Studio's 3D Importer
  --rbxmx  Roblox XML model of the native Parts (boxes, cylinders, spheres); drag into Studio
  --no-primitives  keep boxes/cylinders as meshes too (then the .obj has everything)
  --balls  also turn exact spheres into Ball Parts (off by default: spheres stay meshes)
  --ground translate the model so its lowest point is at Y = 0
Defaults: 1 stud = 0.28 m, smoothing 30 degrees, 20000 triangles per mesh (warning only).";

fn run() -> Result<(), String> {
    let mut args = std::env::args().skip(1);
    let mut input: Option<String> = None;
    let mut luau: Option<String> = None;
    let mut obj: Option<String> = None;
    let mut rbxmx: Option<String> = None;
    let mut opts = Options::default();
    while let Some(a) = args.next() {
        let mut val = |flag: &str| args.next().ok_or_else(|| format!("{flag} needs a value"));
        match a.as_str() {
            "-h" | "--help" => {
                println!("{HELP}");
                return Ok(());
            }
            "--luau" => luau = Some(val("--luau")?),
            "--obj" => obj = Some(val("--obj")?),
            "--rbxmx" => rbxmx = Some(val("--rbxmx")?),
            "--no-primitives" => opts.primitives = false,
            "--balls" => opts.balls = true,
            "--studs-per-metre" => {
                opts.studs_per_metre = val(&a)?.parse().map_err(|_| "bad --studs-per-metre")?
            }
            "--smooth" => opts.smooth_deg = val(&a)?.parse().map_err(|_| "bad --smooth")?,
            "--max-tris" => opts.max_tris = val(&a)?.parse().map_err(|_| "bad --max-tris")?,
            "--ground" => opts.ground = true,
            s if s.starts_with("--") => return Err(format!("unknown option {s}\n{HELP}")),
            _ => {
                if input.replace(a).is_some() {
                    return Err("only one input is accepted".into());
                }
            }
        }
    }
    if opts.studs_per_metre <= 0.0 || !opts.studs_per_metre.is_finite() {
        return Err("--studs-per-metre must be positive".into());
    }
    let input = input.ok_or_else(|| HELP.to_string())?;
    if luau.is_none() && obj.is_none() && rbxmx.is_none() {
        return Err("give at least one of --luau, --obj or --rbxmx".into());
    }
    let src = if input == "-" {
        let mut s = String::new();
        std::io::stdin().read_to_string(&mut s).map_err(|e| e.to_string())?;
        s
    } else {
        std::fs::read_to_string(&input).map_err(|e| format!("{input}: {e}"))?
    };
    let mut scene = Scene::new();
    eval_script(&mut scene, Dialect::Pipe, &src)?;
    let ex = export_scene(&scene, &opts)?;
    for w in &ex.warnings {
        eprintln!("warning: {w}");
    }
    if let Some(p) = luau {
        std::fs::write(&p, to_luau(&ex)).map_err(|e| format!("{p}: {e}"))?;
    }
    if let Some(p) = obj {
        std::fs::write(&p, to_obj(&ex)).map_err(|e| format!("{p}: {e}"))?;
    }
    if let Some(p) = rbxmx {
        std::fs::write(&p, to_rbxmx(&ex, "SculptParts")).map_err(|e| format!("{p}: {e}"))?;
    }
    let tris: usize = ex.meshes.iter().map(|m| m.triangle_count()).sum();
    let size = [
        ex.bounds[1][0] - ex.bounds[0][0],
        ex.bounds[1][1] - ex.bounds[0][1],
        ex.bounds[1][2] - ex.bounds[0][2],
    ];
    println!(
        "OK parts={} meshes={} tris={} size_studs=[{:.2}, {:.2}, {:.2}] (x, y-up, z)",
        ex.primitives.len(),
        ex.meshes.len(),
        tris,
        size[0],
        size[1],
        size[2]
    );
    Ok(())
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("error: {e}");
            ExitCode::from(1)
        }
    }
}
