//! Native reconciliation with the existing Python validators as the authority.
//! Validation stays shared with the desktop and API so policy cannot drift.
#![forbid(unsafe_code)]

use std::collections::{BTreeMap, BTreeSet};

use pyo3::prelude::*;
use serde_json::{Value, json};

const PROFILE_FORMAT: &str = "AutumnGenLogin/profile-metadata-1";

fn validate(document: &Value, profiles: bool) -> Result<Value, String> {
    Python::attach(|py| {
        let module = py
            .import("autumn_genlogin.cloud_merge")
            .map_err(|error| error.to_string())?;
        let validator = module
            .getattr(if profiles { "_profiles" } else { "_workflow" })
            .map_err(|error| error.to_string())?;
        let input = crate::pyconv::to_py(py, document).map_err(|error| error.to_string())?;
        let validated = validator
            .call1((input,))
            .map_err(|error| error.to_string())?;
        crate::pyconv::from_py(&validated)
    })
}

fn python_equal(left: &Value, right: &Value) -> Result<bool, String> {
    Python::attach(|py| {
        let left = crate::pyconv::to_py(py, left)?;
        let right = crate::pyconv::to_py(py, right)?;
        left.bind(py).eq(right.bind(py))
    })
    .map_err(|error| error.to_string())
}

fn rows(document: &Value) -> Result<BTreeMap<String, Value>, String> {
    let validated = validate(document, true)?;
    let object = validated
        .as_object()
        .ok_or_else(|| "ValueError: Invalid encrypted team profile metadata".to_string())?;
    Ok(object
        .iter()
        .map(|(id, row)| (id.clone(), row.clone()))
        .collect())
}

fn outcome(document: Option<Value>, conflicts: Vec<String>) -> Value {
    json!({"$tuple": [document, {"$tuple": conflicts}]})
}

fn conflict(location: &str) -> Value {
    outcome(None, vec![location.to_string()])
}

fn profile_document(merged: BTreeMap<String, Value>) -> Result<Value, String> {
    let document =
        json!({"format": PROFILE_FORMAT, "profiles": merged.into_values().collect::<Vec<_>>()});
    validate(&document, true)?;
    Ok(document)
}

/// Reconcile documents while preserving additive metadata and conflict ordering.
pub fn merge_cloud_documents(
    name: String,
    base: Option<Value>,
    local: Value,
    remote: Option<Value>,
) -> Result<Value, String> {
    if name != "profiles" && name != "workflows" {
        return Err("ValueError: Unknown team document type".to_string());
    }
    let profiles = name == "profiles";
    validate(&local, profiles)?;
    if let Some(base) = &base {
        validate(base, profiles)?;
    }
    if let Some(remote) = &remote {
        validate(remote, profiles)?;
    }
    if !profiles {
        if let Some(remote) = &remote
            && python_equal(remote, &local)?
        {
            return Ok(outcome(Some(local), vec![]));
        }
        let Some(remote) = remote else {
            return Ok(if base.is_none() {
                outcome(Some(local), vec![])
            } else {
                conflict("remote-document-removed")
            });
        };
        let Some(base) = base else {
            return Ok(conflict("no-shared-baseline"));
        };
        if python_equal(&remote, &base)? {
            return Ok(outcome(Some(local), vec![]));
        }
        if python_equal(&local, &base)? {
            return Ok(outcome(Some(remote), vec![]));
        }
        return Ok(conflict("workflow-diverged"));
    }
    let Some(remote) = remote else {
        return Ok(if base.is_none() {
            outcome(Some(local), vec![])
        } else {
            conflict("remote-document-removed")
        });
    };
    let Some(base) = base else {
        return Ok(if remote == local {
            outcome(Some(local), vec![])
        } else {
            conflict("no-shared-baseline")
        });
    };
    let baseline = rows(&base)?;
    let ours = rows(&local)?;
    let theirs = rows(&remote)?;
    let ids: BTreeSet<&String> = baseline
        .keys()
        .chain(ours.keys())
        .chain(theirs.keys())
        .collect();
    let mut merged = BTreeMap::new();
    let mut conflicts = Vec::new();
    for id in ids {
        match (baseline.get(id), ours.get(id), theirs.get(id)) {
            (base, None, None) => {
                if let Some(base) = base {
                    merged.insert(id.clone(), base.clone());
                }
            }
            (_, None, Some(remote)) => {
                merged.insert(id.clone(), remote.clone());
            }
            (_, Some(local), None) => {
                merged.insert(id.clone(), local.clone());
            }
            (None, Some(local), Some(remote)) => {
                if local == remote {
                    merged.insert(id.clone(), local.clone());
                } else {
                    conflicts.push(format!("{id}:new-record"));
                }
            }
            (Some(base), Some(local), Some(remote)) => {
                let keys: BTreeSet<&String> = local
                    .as_object()
                    .ok_or_else(|| "ValueError: Unexpected team metadata fields".to_string())?
                    .keys()
                    .filter(|key| key.as_str() != "id")
                    .collect();
                let expected_fields = keys.len() + 1;
                let mut row = serde_json::Map::new();
                row.insert("id".to_string(), json!(id));
                for key in keys {
                    let selected = if local[key] == remote[key] {
                        Some(&local[key])
                    } else if local[key] == base[key] {
                        Some(&remote[key])
                    } else if remote[key] == base[key] {
                        Some(&local[key])
                    } else {
                        conflicts.push(format!("{id}:{key}"));
                        None
                    };
                    if let Some(value) = selected {
                        row.insert(key.clone(), value.clone());
                    }
                }
                if row.len() == expected_fields {
                    merged.insert(id.clone(), Value::Object(row));
                }
            }
        }
    }
    if !conflicts.is_empty() {
        return Ok(outcome(None, conflicts));
    }
    Ok(outcome(Some(profile_document(merged)?), vec![]))
}

/// First-pull reconciliation refuses divergent same-ID records without a baseline.
pub fn prepare_cloud_profile_pull(
    local: Value,
    remote: Value,
    base: Option<Value>,
) -> Result<Value, String> {
    let mut merged = rows(&local)?;
    let remote_rows = rows(&remote)?;
    if let Some(base) = base {
        validate(&base, true)?;
        return merge_cloud_documents("profiles".to_string(), Some(base), local, Some(remote));
    }
    let mut conflicts = Vec::new();
    for (id, item) in remote_rows {
        if merged.get(&id).is_some_and(|existing| existing != &item) {
            conflicts.push(format!("{id}:unverified-overlap"));
        } else {
            merged.insert(id, item);
        }
    }
    if !conflicts.is_empty() {
        return Ok(outcome(None, conflicts));
    }
    Ok(outcome(Some(profile_document(merged)?), vec![]))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn conflict_result_preserves_python_tuple_shape() {
        assert_eq!(
            conflict("no-shared-baseline"),
            json!({"$tuple": [null, {"$tuple": ["no-shared-baseline"]}]})
        );
    }

    #[test]
    fn unknown_document_name_is_rejected_before_validation() {
        assert_eq!(
            merge_cloud_documents("unknown".to_string(), None, Value::Null, None),
            Err("ValueError: Unknown team document type".to_string())
        );
    }

    #[test]
    fn returned_tuple_preserves_literal_marker_payloads() -> PyResult<()> {
        Python::initialize();
        Python::attach(|py| {
            let json = py.import("json")?;
            for document in [
                r#"{"name":{"$int":"zz"},"tags":{"$tuple":[1]}}"#,
                r#"{"$dict":[["$bytes",[65]]],"nested":{"$num":"abc"}}"#,
            ] {
                let source = json.call_method1("loads", (document,))?;
                let encoded = crate::pyconv::from_py(&source)
                    .map_err(pyo3::exceptions::PyValueError::new_err)?;
                let result = outcome(Some(encoded), vec![]);
                let returned = crate::pyconv::to_py(py, &result)?;
                assert!(returned.bind(py).is_instance_of::<pyo3::types::PyTuple>());
                assert!(returned.bind(py).get_item(0)?.eq(source)?);
                assert!(
                    returned
                        .bind(py)
                        .get_item(1)?
                        .is_instance_of::<pyo3::types::PyTuple>()
                );
            }
            Ok(())
        })
    }
}
