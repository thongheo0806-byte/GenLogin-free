//! Python bindings for `autumn_genlogin/cloud_merge.py`: generated from the signatures in `port.rs` by rust-anything.
//! Regenerate with `rust-anything refresh` after changing them.

#![allow(clippy::too_many_arguments)]

use pyo3::prelude::*;

pub mod js;
pub mod port;
pub mod pyconv;
pub mod pynum;

#[allow(unused_imports)]
use pynum::Num;

fn error(message: String) -> PyErr {
    use pyo3::exceptions as e;
    /// `Err("Kind: text")` for a `Kind` the match below does not know: a built-in exception's name or
    /// `package.module.Class`, called with the text. None when it names no `Exception` subclass or the
    /// class cannot be made from the text alone (its constructor takes more arguments).
    fn named_error(kind: &str, text: &str) -> Option<PyErr> {
        Python::attach(|py| {
            // Each dotted part must be a Python identifier, by Python's own rules (`str.isidentifier`).
            let identifier = |part: &str| {
                pyo3::types::PyString::new(py, part)
                    .call_method0("isidentifier")
                    .and_then(|ok| ok.extract::<bool>())
                    .unwrap_or(false)
            };
            if !kind.split('.').all(identifier) {
                return None;
            }
            let (module, name) = kind.rsplit_once('.').unwrap_or(("builtins", kind));
            let class = py.import(module).ok()?.getattr(name).ok()?;
            let class = class.cast_into::<pyo3::types::PyType>().ok()?;
            if !class
                .is_subclass_of::<pyo3::exceptions::PyException>()
                .ok()?
            {
                return None;
            }
            let value = class.call1((text,)).ok()?;
            if !value.is_instance(&class).ok()? {
                return None;
            }
            Some(PyErr::from_value(value))
        })
    }
    let (kind, text) = message.split_once(": ").unwrap_or(("", message.as_str()));
    let text = text.to_string();
    match kind {
        "TypeError" => e::PyTypeError::new_err(text),
        "KeyError" => e::PyKeyError::new_err(text),
        "IndexError" => e::PyIndexError::new_err(text),
        "OverflowError" => e::PyOverflowError::new_err(text),
        "ZeroDivisionError" => e::PyZeroDivisionError::new_err(text),
        "AttributeError" => e::PyAttributeError::new_err(text),
        "RuntimeError" => e::PyRuntimeError::new_err(text),
        "NotImplementedError" => e::PyNotImplementedError::new_err(text),
        "LookupError" => e::PyLookupError::new_err(text),
        "ArithmeticError" => e::PyArithmeticError::new_err(text),
        "UnicodeError" => e::PyUnicodeError::new_err(text),
        "ValueError" => e::PyValueError::new_err(text),
        _ => named_error(kind, &text).unwrap_or_else(|| e::PyValueError::new_err(message)),
    }
}

fn merge_cloud_documents_inner(
    name: String,
    base: Option<Bound<'_, PyAny>>,
    local: Bound<'_, PyAny>,
    remote: Option<Bound<'_, PyAny>>,
) -> Result<serde_json::Value, String> {
    let base: Option<serde_json::Value> = match &base {
        None => None,
        Some(v) => Some(crate::pyconv::FromPy::from_py(v)?),
    };
    let local: serde_json::Value = crate::pyconv::FromPy::from_py(&local)?;
    let remote: Option<serde_json::Value> = match &remote {
        None => None,
        Some(v) => Some(crate::pyconv::FromPy::from_py(v)?),
    };
    let out = port::merge_cloud_documents(name, base, local, remote)?;
    Ok(out)
}

/// `merge_cloud_documents`.
#[pyfunction]
#[pyo3(name = "merge_cloud_documents", signature = (name, base, local, remote))]
fn merge_cloud_documents(
    py: Python<'_>,
    name: String,
    base: Option<Bound<'_, PyAny>>,
    local: Bound<'_, PyAny>,
    remote: Option<Bound<'_, PyAny>>,
) -> PyResult<Py<PyAny>> {
    merge_cloud_documents_inner(name, base, local, remote)
        .map_err(error)
        .and_then(|v| crate::pyconv::ToPy::to_py(&v, py))
}

fn prepare_cloud_profile_pull_inner(
    local: Bound<'_, PyAny>,
    remote: Bound<'_, PyAny>,
    base: Option<Bound<'_, PyAny>>,
) -> Result<serde_json::Value, String> {
    let local: serde_json::Value = crate::pyconv::FromPy::from_py(&local)?;
    let remote: serde_json::Value = crate::pyconv::FromPy::from_py(&remote)?;
    let base: Option<serde_json::Value> = match &base {
        None => None,
        Some(v) => Some(crate::pyconv::FromPy::from_py(v)?),
    };
    let out = port::prepare_cloud_profile_pull(local, remote, base)?;
    Ok(out)
}

/// `prepare_cloud_profile_pull`.
#[pyfunction]
#[pyo3(name = "prepare_cloud_profile_pull", signature = (local, remote, base=None))]
fn prepare_cloud_profile_pull(
    py: Python<'_>,
    local: Bound<'_, PyAny>,
    remote: Bound<'_, PyAny>,
    base: Option<Bound<'_, PyAny>>,
) -> PyResult<Py<PyAny>> {
    prepare_cloud_profile_pull_inner(local, remote, base)
        .map_err(error)
        .and_then(|v| crate::pyconv::ToPy::to_py(&v, py))
}

#[pymodule]
#[pyo3(name = "_native")]
fn native_module(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("MARKER_CODEC_VERSION", 2)?;
    m.add_function(wrap_pyfunction!(merge_cloud_documents, m)?)?;
    m.add_function(wrap_pyfunction!(prepare_cloud_profile_pull, m)?)?;
    Ok(())
}
