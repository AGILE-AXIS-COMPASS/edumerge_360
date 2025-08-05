import streamlit as st
import subprocess
import os
import tempfile
import shlex

# --- Page Configuration ---
st.set_page_config(
    page_title="Edumerge 360",
    page_icon="🎬",
    layout="wide"
)

# --- Helper Function to Save Uploaded Files ---
def save_uploaded_file(uploaded_file):
    """Saves an uploaded file to a temporary directory and returns the path."""
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(uploaded_file.name)[1]) as tmp_file:
            tmp_file.write(uploaded_file.getvalue())
            return tmp_file.name
    except Exception as e:
        st.error(f"Error saving file: {e}")
        return None

# --- Core FFmpeg Processing Function ---
def process_media(
    professor_video_path,
    students_video_path,
    layout,
    noise_reduction,
    professor_volume,
    students_volume,
    pip_size,
    pip_position
):
    """
    Constructs and runs the FFmpeg command to merge videos and process audio.
    Returns the path to the output file and any errors.
    """
    output_path = tempfile.NamedTemporaryFile(delete=False, suffix=".mp4").name
    
    # Audio processing filters for noise reduction and volume adjustment
    audio_filter = (
        f"[1:a]anlmdn=s={noise_reduction}[denoised_students];"
        f"[0:a]volume={professor_volume}[prof_audio];"
        f"[denoised_students]volume={students_volume}[student_audio];"
        f"[prof_audio][student_audio]amix=inputs=2:duration=longest[aout]"
    )

    # Video processing filters based on layout choice
    video_filter = ""
    if layout == 'Split Screen (Side-by-Side)':
        video_filter = (
            "[0:v]scale=960:1080,setdar=9/16[left];"
            "[1:v]scale=960:1080,setdar=9/16[right];"
            "[left][right]hstack=inputs=2[vout]"
        )
    elif layout == 'Picture-in-Picture':
        pos_map = {
            "Top-Left": "10:10", "Top-Right": "W-w-10:10",
            "Bottom-Left": "10:H-h-10", "Bottom-Right": "W-w-10:H-h-10",
        }
        overlay_pos = pos_map.get(pip_position, "W-w-10:H-h-10")
        video_filter = (
            f"[1:v]scale=iw*{pip_size/100}:-1[pip];"
            f"[0:v][pip]overlay={overlay_pos}[vout]"
        )

    # Construct the final FFmpeg command
    command = [
        'ffmpeg', '-i', professor_video_path, '-i', students_video_path,
        '-filter_complex', f"{audio_filter};{video_filter}",
        '-map', '[vout]', '-map', '[aout]',
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '23',
        '-c:a', 'aac', '-b:a', '192k',
        '-y', output_path
    ]

    try:
        process = subprocess.run(command, check=True, capture_output=True, text=True)
        return output_path, None
    except subprocess.CalledProcessError as e:
        return None, f"FFmpeg Error:\n{e.stderr}"

# --- Streamlit UI ---
st.title("🎬 Edumerge 360: Intelligent Classroom")
st.markdown("Merge and enhance your classroom lecture recordings with ease.")

if 'prof_video_path' not in st.session_state:
    st.session_state.prof_video_path = None
if 'student_video_path' not in st.session_state:
    st.session_state.student_video_path = None

st.header("1. Upload Your Videos")
col1, col2 = st.columns(2)
with col1:
    prof_video = st.file_uploader("Upload Professor's Video", type=["mp4", "mov", "avi"])
with col2:
    student_video = st.file_uploader("Upload Students' Video", type=["mp4", "mov", "avi"])

if prof_video:
    st.session_state.prof_video_path = save_uploaded_file(prof_video)
    st.success(f"Loaded: `{prof_video.name}`")
if student_video:
    st.session_state.student_video_path = save_uploaded_file(student_video)
    st.success(f"Loaded: `{student_video.name}`")

st.header("2. Configure Processing Options")
st.subheader("Audio Enhancement")
col1, col2, col3 = st.columns(3)
with col1:
    noise_reduction_level = st.slider("Noise Reduction (Students)", 0.0, 10.0, 5.0, 0.1)
with col2:
    prof_volume = st.slider("Professor Volume", 0.0, 2.0, 1.2, 0.1)
with col3:
    student_volume = st.slider("Students Volume", 0.0, 2.0, 0.7, 0.1)

st.subheader("Video Layout")
layout_choice = st.radio("Layout:", ('Picture-in-Picture', 'Split Screen (Side-by-Side)'), horizontal=True)

pip_size_percent, pip_position_choice = 25, "Bottom-Right"
if layout_choice == 'Picture-in-Picture':
    col1, col2 = st.columns(2)
    with col1:
        pip_size_percent = st.slider("PiP Size (%)", 15, 50, 25)
    with col2:
        pip_position_choice = st.selectbox("PiP Position", ('Top-Left', 'Top-Right', 'Bottom-Left', 'Bottom-Right'), index=3)

st.header("3. Generate Merged Video")
if st.button("🚀 Generate Video", type="primary"):
    if st.session_state.prof_video_path and st.session_state.student_video_path:
        with st.spinner('Merging videos... Please wait.'):
            output_file, error = process_media(
                st.session_state.prof_video_path, st.session_state.student_video_path,
                layout_choice, noise_reduction_level, prof_volume, student_volume,
                pip_size_percent, pip_position_choice
            )
        if output_file:
            st.success("🎉 Video generation complete!")
            with open(output_file, "rb") as file:
                st.download_button("Download Merged Video", file, "merged_lecture.mp4", "video/mp4")
            os.remove(output_file)
            os.remove(st.session_state.prof_video_path)
            os.remove(st.session_state.student_video_path)
            st.session_state.prof_video_path, st.session_state.student_video_path = None, None
        else:
            st.error("Failed to generate video."); st.code(error, language='bash')
    else:
        st.warning("Please upload both videos before generating.")
