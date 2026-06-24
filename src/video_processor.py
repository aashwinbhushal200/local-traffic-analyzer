import cv2
import os
from pathlib import Path


class VideoProcessor:
    def __init__(self, video_path, output_dir="output", target_fps=1):
        """
        Initialize video processor with frame-skipping.

        Args:
            video_path: Path to MP4 video file
            output_dir: Directory to save outputs
            target_fps: Target frames per second to process (default 1)
        """
        self.video_path = video_path
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.target_fps = target_fps
        self.cap = None
        self.total_frames = 0
        self.video_fps = 0
        self.frame_skip_interval = 0

    def open_video(self):
        """Load video and calculate frame skip interval."""
        self.cap = cv2.VideoCapture(self.video_path)

        if not self.cap.isOpened():
            raise ValueError(f"Cannot open video: {self.video_path}")

        self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.video_fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.frame_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.frame_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        # Calculate skip interval: process every Nth frame to achieve target FPS
        self.frame_skip_interval = max(1, int(self.video_fps / self.target_fps))

        print(f"Video loaded: {self.video_path}")
        print(f"  Total frames: {self.total_frames}")
        print(f"  Video FPS: {self.video_fps}")
        print(f"  Resolution: {self.frame_width}x{self.frame_height}")
        print(f"  Frame skip interval: {self.frame_skip_interval} (processing at ~{self.target_fps} FPS)")

    def detect_motorcycles(self, frame):
        """
        Placeholder: Detect motorcycles using YOLO.

        Args:
            frame: OpenCV frame

        Returns:
            detections: List of motorcycle detections with bounding boxes
        """
        # TODO: Implement YOLO motorcycle detection
        return []

    def read_license_plates(self, frame):
        """
        Placeholder: Extract and read license plates using EasyOCR.

        Args:
            frame: OpenCV frame

        Returns:
            plates: List of detected license plate texts
        """
        # TODO: Implement EasyOCR license plate detection and OCR
        return []

    def filter_by_description(self, frame, detections):
        """
        Placeholder: Filter objects by visual descriptions using VLM.

        Args:
            frame: OpenCV frame
            detections: Object detections from previous steps

        Returns:
            filtered_detections: Filtered detections matching descriptions
                                 like '2 people sitting', 'person with backpack', etc.
        """
        # TODO: Implement Florence-2 or similar VLM for description filtering
        return []

    def process_frame(self, frame_num, frame):
        """
        Process a single frame through all analysis pipelines.

        Args:
            frame_num: Frame number
            frame: OpenCV frame

        Returns:
            results: Dictionary with all detection and analysis results
        """
        results = {
            "frame_num": frame_num,
            "timestamp_sec": frame_num / self.video_fps,
            "motorcycles": self.detect_motorcycles(frame),
            "license_plates": self.read_license_plates(frame),
            "filtered_objects": self.filter_by_description(frame, [])
        }
        return results

    def process_video(self):
        """Main video processing loop with frame skipping."""
        if self.cap is None:
            self.open_video()

        frame_num = 0
        processed_frames = 0
        all_results = []

        print(f"\nStarting video analysis...")

        while True:
            ret, frame = self.cap.read()

            if not ret:
                break

            # Process only frames matching skip interval
            if frame_num % self.frame_skip_interval == 0:
                processed_frames += 1
                timestamp = frame_num / self.video_fps

                print(f"  Processing frame {frame_num} (timestamp: {timestamp:.2f}s) "
                      f"[{processed_frames} of ~{self.total_frames // self.frame_skip_interval}]")

                # Run analysis pipeline
                results = self.process_frame(frame_num, frame)
                all_results.append(results)

            frame_num += 1

        self.cap.release()

        print(f"\nProcessing complete!")
        print(f"  Frames processed: {processed_frames}")
        print(f"  Video duration: {self.total_frames / self.video_fps:.2f} seconds")

        return all_results


def main():
    """Example usage of VideoProcessor."""
    # Look for MP4 files in videos directory
    videos_dir = Path("videos")
    mp4_files = list(videos_dir.glob("*.mp4"))

    if not mp4_files:
        print(f"No MP4 files found in {videos_dir}")
        print("Please add an MP4 file to the videos/ directory.")
        return

    # Process first video found
    video_path = mp4_files[0]
    print(f"Found video: {video_path}")

    processor = VideoProcessor(
        video_path=video_path,
        output_dir="output",
        target_fps=1
    )

    results = processor.process_video()

    # TODO: Save results to output directory (JSON, CSV, etc.)
    print(f"\nTotal detections: {len(results)}")


if __name__ == "__main__":
    main()
