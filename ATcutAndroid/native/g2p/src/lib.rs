//! JNI face of sea-g2p for `app.atcut.editor.SeaG2p`: open the dictionary, normalise, phonemise.

use std::panic::{catch_unwind, AssertUnwindSafe};

use jni::objects::{JClass, JString};
use jni::sys::{jboolean, jlong, jstring};
use jni::JNIEnv;
use sea_g2p_rs::g2p::G2PEngine;
use sea_g2p_rs::lang::vi::Normalizer;

struct Handle {
    normalizer: Normalizer,
    engine: G2PEngine,
}

fn text_of(env: &mut JNIEnv, value: &JString) -> Option<String> {
    env.get_string(value).ok().map(Into::into)
}

/// A new Java string, or null after raising IllegalStateException.
fn give(env: &mut JNIEnv, result: Option<String>, what: &str) -> jstring {
    if let Some(text) = result {
        if let Ok(value) = env.new_string(text) {
            return value.into_raw();
        }
    }
    let _ = env.throw_new("java/lang/IllegalStateException", what);
    std::ptr::null_mut()
}

/// 0 when the dictionary cannot be opened.
#[no_mangle]
pub extern "system" fn Java_app_atcut_editor_SeaG2p_open(mut env: JNIEnv, _class: JClass, path: JString) -> jlong {
    let Some(path) = text_of(&mut env, &path) else { return 0 };
    let built = catch_unwind(AssertUnwindSafe(|| {
        let engine = G2PEngine::new(&path).ok()?;
        Some(Handle { normalizer: Normalizer::new("vi", Some(&path)), engine })
    }));
    match built {
        Ok(Some(handle)) => Box::into_raw(Box::new(handle)) as jlong,
        _ => 0,
    }
}

/// Numbers, dates and abbreviations written out as words.
#[no_mangle]
pub extern "system" fn Java_app_atcut_editor_SeaG2p_normalize(mut env: JNIEnv, _class: JClass, handle: jlong, text: JString, punc: jboolean) -> jstring {
    let input = text_of(&mut env, &text);
    let result = input.and_then(|input| {
        let handle = unsafe { (handle as *const Handle).as_ref() }?;
        catch_unwind(AssertUnwindSafe(|| handle.normalizer.normalize(&input, punc != 0))).ok()
    });
    give(&mut env, result, "normalize failed")
}

/// The sounds of already normalised text.
#[no_mangle]
pub extern "system" fn Java_app_atcut_editor_SeaG2p_phonemize(mut env: JNIEnv, _class: JClass, handle: jlong, text: JString) -> jstring {
    let input = text_of(&mut env, &text);
    let result = input.and_then(|input| {
        let handle = unsafe { (handle as *const Handle).as_ref() }?;
        catch_unwind(AssertUnwindSafe(|| handle.engine.phonemize(&input))).ok()
    });
    give(&mut env, result, "phonemize failed")
}

/// The rule for the punctuation at the end of a piece.
#[no_mangle]
pub extern "system" fn Java_app_atcut_editor_SeaG2p_puncNorm(mut env: JNIEnv, _class: JClass, text: JString) -> jstring {
    let input = text_of(&mut env, &text);
    let result = input.map(|input| sea_g2p_rs::punc::apply_punc_norm(&input));
    give(&mut env, result, "punctuation failed")
}

#[no_mangle]
pub extern "system" fn Java_app_atcut_editor_SeaG2p_close(_env: JNIEnv, _class: JClass, handle: jlong) {
    if handle != 0 {
        drop(unsafe { Box::from_raw(handle as *mut Handle) });
    }
}
