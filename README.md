# Orgo VM Remote Console

A lightweight web-based console for executing bash commands on an Orgo VM instance.

## Features

- ✅ Web-based UI for connecting to Orgo VMs
- ✅ Real-time command execution with output display
- ✅ Responsive design with dark theme
- ✅ Verbose console logging for debugging
- ✅ Resizable text areas for commands and output
- ✅ Connection status indicator

## Requirements

- Python 3.7+
- Valid Orgo API credentials

## Setup

1. Clone or download this repository
2. Create a `.env` file with your Orgo credentials:
   ```
   ORGO_API_KEY=your_api_key_here
   ORGO_COMPUTER_ID=your_computer_id_here
   ```
3. Run the server:
   ```
   python3 remote_console.py
   ```
4. Open your browser and navigate to `http://localhost:8000`

## Usage

1. Click **CONNECT to VM** to test the connection
2. Check the **API feedback & errors** section for connection status
3. Enter bash commands in the **Command input** field (supports multi-line, max 5 lines)
4. Click **[EXECUTE]** to run the command
5. View terminal output in the **VM terminal results** section
6. Check the **API feedback & errors** section for status and error messages

## Architecture

- **Backend**: Python HTTP server with Orgo API integration
- **Frontend**: Vanilla JavaScript with responsive CSS
- **API**: RESTful endpoints for `/connect` and `/execute`

## Logging

The console includes verbose logging at both frontend and backend levels:
- Frontend: Browser console shows `[REQUEST]`, `[RESPONSE]`, `[CONNECT]`, `[EXECUTE]` logs
- Backend: Server terminal shows `[HANDLE_CONNECT]` and `[EXEC_REMOTE]` logs

## UI Layout (v2.3)

**Reordered for optimal workflow:**
- **Command Input**: Compact 5-line textarea for entering bash commands
- **VM Terminal Results**: Full output display from executed commands
- **API Feedback & Errors**: Status messages, exit codes, and error details

## Features Added (v2.4)

- **OpenClaw Cheatsheet**: Quick access button (🦞) with common commands
- **Command Injection**: Click any command to inject it into the input field
- **Responsive Popover**: Modal overlay with easy close (click X or overlay)

## Version

Current version: v2.4
