import matplotlib.pyplot as plt
import numpy as np
import os

# Ensure target directories exist
os.makedirs("images", exist_ok=True)

# Set clean publication style
plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
fig_width, fig_height = 8, 4.8

# ====================================================================
# Figure 6.1: Verification Time for 1 to 5 Students (saved as 2.jpg)
# ====================================================================
students = np.array([1, 2, 3, 4, 5])
manual_time_sec = students * 8.0     # 8s per student to check register and call
rfid_time_sec = students * 5.0       # 5s per student to queue and scan badge
ai_time_sec = np.array([1.2, 1.5, 1.9, 2.3, 2.7])  # simultaneous parallel detection in seconds

fig, ax = plt.subplots(figsize=(fig_width, fig_height), dpi=300)
ax.plot(students, manual_time_sec, 'o-', color='#D9534F', linewidth=2.5, markersize=8, label='Manual Roll-Call (Sequential Check)')
ax.plot(students, rfid_time_sec, 's-', color='#F0AD4E', linewidth=2.5, markersize=8, label='Fingerprint / RFID (Sequential Door Queue)')
ax.plot(students, ai_time_sec, '^-', color='#2E7D32', linewidth=3.0, markersize=9, label='Proposed AI System (Simultaneous Frame Detection)')

ax.set_title('Attendance Verification Time for 1 to 5 Concurrent Students', fontsize=13, fontweight='bold', pad=12)
ax.set_xlabel('Number of Students Simultaneously in View', fontsize=11, fontweight='bold')
ax.set_ylabel('Verification Time (Seconds)', fontsize=11, fontweight='bold')
ax.set_xticks(students)
ax.set_ylim(0, 48)
ax.grid(True, linestyle='--', alpha=0.6)
ax.legend(fontsize=10, loc='upper left', frameon=True, framealpha=0.95)

# Annotate AI advantage
for s, t in zip(students, ai_time_sec):
    ax.annotate(f'{t:.1f}s', xy=(s, t), xytext=(0, 6), textcoords='offset points',
                ha='center', fontsize=9, fontweight='bold', color='#2E7D32')

plt.tight_layout()
fig.savefig('images/2.jpg', dpi=300)
fig.savefig('2.jpg', dpi=300)
plt.close(fig)

# ====================================================================
# Figure 6.2: Prototype Performance & Accuracy for 1 to 5 Students (saved as 3.jpg)
# ====================================================================
students_labels = ['1 Student', '2 Students', '3 Students', '4 Students', '5 Students']
accuracy = [96.2, 94.8, 93.1, 91.0, 88.5]
fps = [37.5, 34.2, 31.8, 29.5, 27.6]

x = np.arange(len(students_labels))
width = 0.35

fig, ax1 = plt.subplots(figsize=(fig_width, fig_height), dpi=300)

color1 = '#2E7D32'
rects1 = ax1.bar(x - width/2, accuracy, width, label='Recognition Accuracy (%)', color=color1, alpha=0.9)
ax1.set_ylabel('Recognition Accuracy (%)', color=color1, fontsize=11, fontweight='bold')
ax1.set_ylim(70, 105)
ax1.tick_params(axis='y', labelcolor=color1)
ax1.set_xticks(x)
ax1.set_xticklabels(students_labels, fontsize=10, fontweight='bold')

# Secondary axis for Frame Rate (FPS)
ax2 = ax1.twinx()
color2 = '#1976D2'
rects2 = ax2.bar(x + width/2, fps, width, label='Processing Frame Rate (FPS)', color=color2, alpha=0.9)
ax2.set_ylabel('Frame Rate (FPS)', color=color2, fontsize=11, fontweight='bold')
ax2.axhline(25, color='#E65100', linestyle='--', linewidth=1.8, label='Real-Time Baseline (25 FPS)')
ax2.set_ylim(15, 45)
ax2.tick_params(axis='y', labelcolor=color2)
ax2.grid(False)

plt.title('Prototype Performance Metrics for 1 to 5 Concurrent Students', fontsize=13, fontweight='bold', pad=12)

# Value labels on bars
for r in rects1:
    h = r.get_height()
    ax1.annotate(f'{h:.1f}%', xy=(r.get_x() + r.get_width()/2, h), xytext=(0, 3),
                 textcoords='offset points', ha='center', fontsize=8.5, fontweight='bold')

for r in rects2:
    h = r.get_height()
    ax2.annotate(f'{h:.1f}', xy=(r.get_x() + r.get_width()/2, h), xytext=(0, 3),
                 textcoords='offset points', ha='center', fontsize=8.5, fontweight='bold')

lines1, labels1 = ax1.get_legend_handles_labels()
lines2, labels2 = ax2.get_legend_handles_labels()
ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper right', fontsize=9, frameon=True, framealpha=0.95)

plt.tight_layout()
fig.savefig('images/3.jpg', dpi=300)
fig.savefig('3.jpg', dpi=300)
plt.close(fig)

print("Generated 2.jpg and 3.jpg successfully for 1 to 5 students prototype!")
