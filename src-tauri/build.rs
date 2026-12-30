use std::{fs, path::Path};

fn watch_resource_tree(dir: &Path) {
    println!("cargo:rerun-if-changed={}", dir.display());
    let Ok(entries) = fs::read_dir(dir) else {
        return;
    };
    for entry in entries.flatten() {
        let path = entry.path();
        if path.is_dir() {
            if path.file_name().and_then(|name| name.to_str()) != Some("__pycache__") {
                watch_resource_tree(&path);
            }
        } else {
            println!("cargo:rerun-if-changed={}", path.display());
        }
    }
}

fn main() {
    watch_resource_tree(Path::new(
        "../tools/material-extraction/material_extraction",
    ));
    watch_resource_tree(Path::new("../tools/sermon-rag/sermon_rag"));
    tauri_build::build();
}
