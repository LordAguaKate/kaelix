use std::env;
use std::fs;
use std::path::{Path, PathBuf};

use serde::Deserialize;

#[derive(Debug, Clone, Default, PartialEq, Eq, Deserialize)]
#[serde(default)]
pub struct IpcConfig {
    pub socket_path: Option<String>,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Deserialize)]
#[serde(default)]
pub struct BodyAppsConfig {
    pub terminal: Option<String>,
    pub browser: Option<String>,
    pub files: Option<String>,
    pub editor: Option<String>,
}

impl BodyAppsConfig {
    fn normalize_and_validate(&mut self) -> Result<(), String> {
        normalize_app_field("body.apps.terminal", &mut self.terminal)?;
        normalize_app_field("body.apps.browser", &mut self.browser)?;
        normalize_app_field("body.apps.files", &mut self.files)?;
        normalize_app_field("body.apps.editor", &mut self.editor)?;
        Ok(())
    }
}

fn normalize_app_field(field: &str, slot: &mut Option<String>) -> Result<(), String> {
    if let Some(raw) = slot.as_ref() {
        let trimmed = raw.trim();
        if trimmed.is_empty() {
            return Err(format!("El campo '{field}' no puede estar vacío."));
        }
        if trimmed.chars().any(char::is_control) {
            return Err(format!(
                "El campo '{field}' contiene caracteres de control no permitidos."
            ));
        }
        *slot = Some(trimmed.to_string());
    }
    Ok(())
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Deserialize)]
#[serde(default)]
pub struct BodySettings {
    pub apps: BodyAppsConfig,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Deserialize)]
#[serde(default)]
pub struct KaelixBodyConfig {
    pub ipc: IpcConfig,
    pub body: BodySettings,
}

impl KaelixBodyConfig {
    pub fn resolve_socket_path(&self, fallback: impl FnOnce() -> PathBuf) -> PathBuf {
        self.ipc
            .socket_path
            .as_deref()
            .map(str::trim)
            .filter(|s| !s.is_empty())
            .map(PathBuf::from)
            .unwrap_or_else(fallback)
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct LoadedConfig {
    pub config: KaelixBodyConfig,
    pub loaded_from: Option<PathBuf>,
}

pub fn load_config(explicit_path: Option<&Path>) -> Result<LoadedConfig, String> {
    let cwd = env::current_dir().unwrap_or_else(|_| PathBuf::from("."));
    let mut search_dirs = vec![cwd.clone()];
    if let Some(parent) = cwd.parent() {
        search_dirs.push(parent.to_path_buf());
    }

    load_config_with_env(explicit_path, &search_dirs, |key| env::var(key).ok())
}

pub fn load_config_with_env<F>(
    explicit_path: Option<&Path>,
    search_dirs: &[PathBuf],
    env_lookup: F,
) -> Result<LoadedConfig, String>
where
    F: Fn(&str) -> Option<String>,
{
    let env_config_path = env_lookup("KAELIX_CONFIG")
        .map(|s| s.trim().to_string())
        .filter(|s| !s.is_empty())
        .map(PathBuf::from);

    let explicit_target = explicit_path.map(Path::to_path_buf).or(env_config_path);

    let (mut config, loaded_from) = if let Some(target) = explicit_target {
        if !target.exists() {
            return Err(format!(
                "Archivo de configuración no encontrado: {}",
                target.display()
            ));
        }
        let parsed = parse_toml_file(&target)?;
        (parsed, Some(target))
    } else if let Some(found) = search_dirs
        .iter()
        .map(|dir| dir.join("config.toml"))
        .find(|candidate| candidate.exists())
    {
        let parsed = parse_toml_file(&found)?;
        (parsed, Some(found))
    } else {
        (KaelixBodyConfig::default(), None)
    };

    if let Some(env_socket) = env_lookup("KAELIX_IPC_SOCKET")
        .map(|s| s.trim().to_string())
        .filter(|s| !s.is_empty())
    {
        config.ipc.socket_path = Some(env_socket);
    }

    config.body.apps.normalize_and_validate()?;

    Ok(LoadedConfig {
        config,
        loaded_from,
    })
}

fn parse_toml_file(path: &Path) -> Result<KaelixBodyConfig, String> {
    let content = fs::read_to_string(path)
        .map_err(|err| format!("No se pudo leer '{}': {err}", path.display()))?;
    toml::from_str::<KaelixBodyConfig>(&content)
        .map_err(|err| format!("Error al parsear '{}': {err}", path.display()))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{SystemTime, UNIX_EPOCH};

    fn make_temp_dir(label: &str) -> PathBuf {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("reloj del sistema inválido")
            .as_nanos();
        let dir = env::temp_dir().join(format!("kaelix_body_cfg_{label}_{nanos}"));
        fs::create_dir_all(&dir).expect("no se pudo crear directorio temporal");
        dir
    }

    #[test]
    fn returns_defaults_when_no_config_file_exists() {
        let dir = make_temp_dir("defaults");
        let loaded = load_config_with_env(None, std::slice::from_ref(&dir), |_| None)
            .expect("debe cargar valores por defecto");

        assert_eq!(loaded.loaded_from, None);
        assert_eq!(loaded.config, KaelixBodyConfig::default());
        let _ = fs::remove_dir_all(dir);
    }

    #[test]
    fn parses_shared_repo_config_example_toml() {
        let example_path = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("..")
            .join("config.example.toml");

        let loaded = load_config_with_env(Some(&example_path), &[], |_| None)
            .expect("debe parsear config.example.toml ignorando secciones de brain");

        assert_eq!(loaded.loaded_from, Some(example_path));
        assert_eq!(loaded.config.ipc.socket_path, None);
        assert_eq!(loaded.config.body.apps.terminal, None);
    }

    #[test]
    fn reads_body_apps_and_applies_env_socket_override() {
        let dir = make_temp_dir("override");
        let cfg_file = dir.join("config.toml");
        fs::write(
            &cfg_file,
            r#"
[ipc]
socket_path = "/tmp/from-toml.sock"
timeout_s = 2.0

[body.apps]
terminal = "  kitty  "
editor = "nvim"
"#,
        )
        .expect("no se pudo escribir config.toml");

        let loaded = load_config_with_env(None, std::slice::from_ref(&dir), |key| match key {
            "KAELIX_IPC_SOCKET" => Some("/tmp/from-env.sock".to_string()),
            _ => None,
        })
        .expect("debe aplicar override de entorno");

        assert_eq!(loaded.loaded_from, Some(cfg_file));
        assert_eq!(
            loaded.config.ipc.socket_path.as_deref(),
            Some("/tmp/from-env.sock")
        );
        assert_eq!(loaded.config.body.apps.terminal.as_deref(), Some("kitty"));
        assert_eq!(loaded.config.body.apps.editor.as_deref(), Some("nvim"));
        assert_eq!(loaded.config.body.apps.browser, None);
        let _ = fs::remove_dir_all(dir);
    }

    #[test]
    fn rejects_missing_explicit_file_and_blank_app_override() {
        let dir = make_temp_dir("invalid");
        let missing = dir.join("no_existe.toml");
        assert!(load_config_with_env(Some(&missing), &[], |_| None).is_err());

        let blank_cfg = dir.join("config.toml");
        fs::write(&blank_cfg, "[body.apps]\nterminal = \"   \"\n")
            .expect("no se pudo escribir config inválida");
        assert!(load_config_with_env(None, std::slice::from_ref(&dir), |_| None).is_err());

        let _ = fs::remove_dir_all(dir);
    }
}
